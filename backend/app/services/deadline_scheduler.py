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

from app.db import get_db_session
from app.repositories.postgresqldb.postgres_boardgames_repository import PostgresBoardGameRepository
from app.repositories.postgresqldb.postgres_gamesessions_repository import PostgresGameSessionsRepository
from app.repositories.postgresqldb.postgres_notifications_repository import PostgresNotificationsRepository
from app.repositories.postgresqldb.postgres_oauth_token_repository import PostgresOAuthTokenRepository
from app.repositories.postgresqldb.postgres_playgroups_repository import PostgresPlaygroupRepository
from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository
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
                "deadline scheduler: calendar sync failed for user %(TargetUserId)s, session %(SessionId)s",
                {"TargetUserId": str(participant.user_id), "SessionId": str(session.id)},
            )


async def reconcile_expired_sessions() -> None:
    """Single tick of the scheduler. Idempotent — safe to run concurrently
    with the lazy read-path check because `check_and_close_session` re-reads
    status and short-circuits on anything other than VOTING."""
    # Import locally to break the circular dependency:
    # gamesessions_router -> (nothing that pulls this module)
    # this module -> gamesessions_router.check_and_close_session
    from app.api import gamesessions_router

    try:
        expired = await PostgresGameSessionsRepository().find_expired_voting_sessions()
    except Exception:
        logger.exception("deadline scheduler: failed to query expired sessions")
        return

    if not expired:
        return

    logger.info("deadline scheduler: reconciling %(Expired)d expired session(s)", {"Expired": len(expired)})

    # outcome of the tick: new status -> count ("unchanged", "failed" too)
    outcome: dict[str, int] = {}
    for session in expired:
        try:
            # One unit of work per session (F4-01): closing, poll updates and
            # notifications commit together, and a failure only rolls back
            # this session, not the others of the tick.
            async with get_db_session() as db:
                gs_repo = PostgresGameSessionsRepository(db)
                pg_repo = PostgresPlaygroupRepository(db)
                group = await pg_repo.get_by_id(session.play_group_id)
                group_name = group.name if group else ""
                previous_status = session.status

                await gamesessions_router.check_and_close_session(
                    session.id, gs_repo, PostgresBoardGameRepository(db), group_name,
                    playgroups_repo=pg_repo,
                    notifications_repo=PostgresNotificationsRepository(db),
                )
                updated = await gs_repo.get_by_id(session.id)

            # Google Calendar calls happen after the commit, outside the
            # transaction: standalone repositories.
            changed = bool(updated and updated.status != previous_status)
            key = updated.status.name.lower() if changed and updated else "unchanged"
            outcome[key] = outcome.get(key, 0) + 1
            if changed and updated:
                await _sync_calendar_for_session(
                    updated, group, PostgresBoardGameRepository(),
                    PostgresUserRepository(), PostgresOAuthTokenRepository(),
                )
        except Exception:
            outcome["failed"] = outcome.get("failed", 0) + 1
            logger.exception(
                "deadline scheduler: reconcile failed for session %(SessionId)s",
                {"SessionId": str(session.id)},
            )

    logger.info(
        "deadline scheduler: tick done, %(Closed)d closed, %(TieBreak)d tie-break, "
        "%(Cancelled)d cancelled, %(Unchanged)d unchanged, %(Failed)d failed",
        {
            "Closed": outcome.get("closed", 0),
            "TieBreak": outcome.get("tie_break", 0),
            "Cancelled": outcome.get("cancelled", 0),
            "Unchanged": outcome.get("unchanged", 0),
            "Failed": outcome.get("failed", 0),
        },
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
