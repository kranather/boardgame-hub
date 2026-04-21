"""Background scheduler that enforces session voting deadlines.

Conceptually the Python counterpart of an ASP.NET IHostedService: it runs in
the FastAPI event loop, fires a periodic job that closes any VOTING session
whose deadline has passed, and shuts down cleanly with the app.

The read-path (`_reconcile_if_deadline_expired`) is still in place as a
fallback — this scheduler removes the requirement that someone open a session
for it to progress.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.dependencies import (
    get_boardgames_repository,
    get_gamesessions_repository,
    get_notifications_repository,
    get_oauth_token_repository,
    get_playgroups_repository,
    get_user_repository,
)
from app.helpers import google_calendar_service
from app.repositories.models.game_session_repo import (
    GameSessionParticipantState,
    GameSessionState,
)

logger = logging.getLogger(__name__)

_JOB_ID = "session_deadline_reconcile"
_scheduler: AsyncIOScheduler | None = None


def _interval_seconds() -> int:
    raw = os.environ.get("DEADLINE_SCHEDULER_INTERVAL_SECONDS", "300")
    try:
        value = int(raw)
    except ValueError:
        value = 300
    return max(30, value)


async def _sync_calendar_for_session(session, group, boardgames_repo, users_repo, oauth_tokens_repo) -> None:
    if group is None:
        return
    game_id = session.final_boardgame_id or session.fixed_boardgame_id
    game_name: str | None = None
    if game_id:
        game = await boardgames_repo.get_by_id(game_id)
        if game:
            game_name = game.canonical_name

    cancelled = session.status == GameSessionState.CANCELLED
    for participant in session.participants:
        try:
            if cancelled or participant.status == GameSessionParticipantState.DECLINED:
                await google_calendar_service.delete_event(
                    participant.user_id, session.id, users_repo, oauth_tokens_repo,
                )
            else:
                await google_calendar_service.upsert_event(
                    participant.user_id, session, group.name, game_name,
                    users_repo, oauth_tokens_repo,
                )
        except Exception:
            logger.exception(
                "deadline scheduler: calendar sync failed for user=%s session=%s",
                participant.user_id, session.id,
            )


async def reconcile_expired_sessions() -> None:
    """Single tick of the scheduler. Idempotent — safe to run concurrently
    with the lazy read-path check because `check_and_close_session` re-reads
    status and short-circuits on anything other than VOTING."""
    # Import locally to break the circular dependency:
    # gamesessions_router -> (nothing that pulls this module)
    # this module -> gamesessions_router.check_and_close_session
    from app.api import gamesessions_router

    gs_repo = get_gamesessions_repository()
    pg_repo = get_playgroups_repository()
    bg_repo = get_boardgames_repository()
    n_repo = get_notifications_repository()
    u_repo = get_user_repository()
    oa_repo = get_oauth_token_repository()

    try:
        expired = await gs_repo.find_expired_voting_sessions()
    except Exception:
        logger.exception("deadline scheduler: failed to query expired sessions")
        return

    if not expired:
        return

    logger.info("deadline scheduler: reconciling %d expired session(s)", len(expired))

    for session in expired:
        try:
            group = await pg_repo.get_by_id(session.play_group_id)
            group_name = group.name if group else ""
            previous_status = session.status

            await gamesessions_router.check_and_close_session(
                session.id, gs_repo, bg_repo, group_name,
                playgroups_repo=pg_repo, notifications_repo=n_repo,
            )

            updated = await gs_repo.get_by_id(session.id)
            if updated and updated.status != previous_status:
                await _sync_calendar_for_session(
                    updated, group, bg_repo, u_repo, oa_repo,
                )
        except Exception:
            logger.exception(
                "deadline scheduler: reconcile failed for session=%s", session.id,
            )


def start_scheduler() -> None:
    """Start the background scheduler. Idempotent — no-op if already running."""
    global _scheduler
    if _scheduler is not None:
        return

    if os.environ.get("DEADLINE_SCHEDULER_DISABLED") == "1":
        logger.info("deadline scheduler: disabled via DEADLINE_SCHEDULER_DISABLED=1")
        return

    interval = _interval_seconds()
    _scheduler = AsyncIOScheduler(timezone=timezone.utc)
    _scheduler.add_job(
        reconcile_expired_sessions,
        trigger="interval",
        seconds=interval,
        id=_JOB_ID,
        coalesce=True,
        max_instances=1,
        next_run_time=datetime.now(timezone.utc) + timedelta(seconds=5),
    )
    _scheduler.start()
    logger.info("deadline scheduler: started (interval=%ds)", interval)


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is None:
        return
    try:
        _scheduler.shutdown(wait=False)
    except Exception:
        logger.exception("deadline scheduler: shutdown failed")
    finally:
        _scheduler = None
        logger.info("deadline scheduler: stopped")
