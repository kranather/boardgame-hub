"""Game session rules: closing, tie-break, notifications, calendar sync (F4-03).

Used by the router (app/api/gamesessions_router.py), by the deadline scheduler
and by the flows that change who takes part in a session (leaving a group,
deleting an account). Nothing here knows about HTTP requests: the router checks
permissions and shapes the answers; the rules live here.
"""
from datetime import datetime
import logging
import uuid

from fastapi import BackgroundTasks

from app.dependencies import (
    standalone_oauth_token_repository,
    standalone_user_repository,
)
from app.helpers import google_calendar_service
from app.helpers.helper_service import generate_uuid, now_iso
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.abstractions.notifications_repository import (
    NotificationsRepository,
)
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.game_session_repo import (
    GameSessionFilter,
    GameSessionParticipantState,
    GameSessionState,
)
from app.repositories.models.notification_repo import (
    NewNotificationDb,
    NotificationDataDb,
    NotificationType,
)
from app.repositories.models.playgroup_repo import PlayGroupMemberRole

logger = logging.getLogger(__name__)


def truncate_group_name(name: str) -> str:
    return name[:12] + "..." if len(name) > 15 else name


def build_summary(group_name: str, status: GameSessionState, game_name: str | None = None) -> str:
    short = truncate_group_name(group_name)
    if game_name:
        return f"{short} - {truncate_group_name(game_name)}"
    return f"{short} - Game Session - {status.value.capitalize()}"


async def schedule_session_reconcile(
    session_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    gamesessions_repo: GameSessionsRepository,
    playgroups_repo: PlaygroupRepository,
    boardgames_repo: BoardgamesRepository,
) -> None:
    """Schedule Google Calendar reconciliation for each participant of
    `session_id`. Background-only — must not affect the caller's response.
    Cancelled sessions → delete the event for every participant; otherwise
    upsert for non-declined participants and delete for declined ones."""
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        return
    group = await playgroups_repo.get_by_id(session.play_group_id)
    if not group:
        return

    game_id = session.final_boardgame_id or session.fixed_boardgame_id
    game_name: str | None = None
    if game_id:
        game = await boardgames_repo.get_by_id(game_id)
        if game:
            game_name = game.canonical_name

    cancelled = session.status == GameSessionState.CANCELLED
    # The tasks run after the request's unit of work has been committed and
    # closed: they get their own repositories (F4-01).
    users_repo = standalone_user_repository()
    oauth_tokens_repo = standalone_oauth_token_repository()

    for p in session.participants:
        if cancelled or p.status == GameSessionParticipantState.DECLINED:
            background_tasks.add_task(
                google_calendar_service.delete_event,
                p.user_id, session.id, users_repo, oauth_tokens_repo,
            )
        else:
            background_tasks.add_task(
                google_calendar_service.upsert_event,
                p.user_id, session, group.name, game_name,
                users_repo, oauth_tokens_repo,
            )


def tally_winners(poll) -> set[uuid.UUID]:
    """Return the set of option ids tied for the highest vote count.

    When no votes have been cast (e.g. a deadline expires before anyone voted)
    every option is returned, so the caller sees a tie across the full ballot
    and routes the session to TIE_BREAK.
    """
    if not poll:
        return set()
    counts: dict[uuid.UUID, int] = {}
    for v in poll.votes:
        counts[v.option_id] = counts.get(v.option_id, 0) + 1
    if not counts:
        return {o.id for o in poll.options}
    max_votes = max(counts.values())
    return {oid for oid, c in counts.items() if c == max_votes}


def resolve_date_option(option_id: uuid.UUID, date_poll) -> datetime | None:
    opt = next((o for o in date_poll.options if o.id == option_id), None)
    if not opt:
        return None
    # Don't re-combine with time.min: the poll option's `date` is already a
    # full datetime anchored to the submitter's local midnight (as UTC).
    # datetime.combine(dt, time.min) would strip the UTC offset and shift the
    # calendar day backward for clients east of UTC.
    if opt.time:
        return datetime.combine(opt.date, opt.time)
    return opt.date


def resolve_game_option(option_id: uuid.UUID, game_poll) -> uuid.UUID | None:
    opt = next((o for o in game_poll.options if o.id == option_id), None)
    return opt.boardgame_id if opt else None


def deadline_expired(session) -> bool:
    return bool(session.deadline and session.deadline <= now_iso())


async def notify_session_participants(
    session,
    notifications_repo: NotificationsRepository,
    notification_type: NotificationType,
    title: str,
    message: str,
    exclude_user_id: uuid.UUID | None = None,
) -> None:
    for p in session.participants:
        if exclude_user_id is not None and p.user_id == exclude_user_id:
            continue
        if p.status == GameSessionParticipantState.DECLINED:
            continue
        notification = NewNotificationDb(
            id=generate_uuid(),
            user_id=p.user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            read=False,
            created_at=now_iso(),
            data=NotificationDataDb(
                group_id=session.play_group_id, session_id=session.id
            ),
        )
        await notifications_repo.create_new_notification(notification)


async def notify_group_admins_tie_break(
    session,
    group,
    notifications_repo: NotificationsRepository,
) -> None:
    for member in group.members:
        if member.role != PlayGroupMemberRole.ROLE_ADMIN:
            continue
        notification = NewNotificationDb(
            id=generate_uuid(),
            user_id=member.user_id,
            notification_type=NotificationType.SESSION_TIE_BREAK,
            title="Session needs tie-break",
            message=f"A session in {group.name} ended with tied votes and needs your decision.",
            read=False,
            created_at=now_iso(),
            data=NotificationDataDb(
                group_id=session.play_group_id, session_id=session.id
            ),
        )
        await notifications_repo.create_new_notification(notification)


async def check_and_close_session(
    session_id: uuid.UUID,
    gamesessions_repo: GameSessionsRepository,
    boardgames_repo: BoardgamesRepository,
    group_name: str,
    playgroups_repo: PlaygroupRepository | None = None,
    notifications_repo: NotificationsRepository | None = None,
):
    """Evaluate the closure gate and finalize the session if ready.

    Gate is satisfied when either:
      (a) every invitee has responded (no pending) AND every accepted
          participant has voted on every active poll, or
      (b) the deadline has passed (pending participants are auto-declined
          and unvoted-but-accepted participants are treated as abstentions).

    If the gate is satisfied but nobody accepted, the session is CANCELLED.

    When a tie is detected on any poll, the session moves to TIE_BREAK and
    admins are notified so they can force-close with an explicit pick.
    """
    session = await gamesessions_repo.get_by_id(session_id)
    if not session or session.status != GameSessionState.VOTING:
        return

    deadline_fired = deadline_expired(session)
    if deadline_fired:
        await gamesessions_repo.auto_decline_pending(session_id)
        session = await gamesessions_repo.get_by_id(session_id)
        if not session:
            return

    # Before the deadline, wait for every invitee to respond — otherwise a
    # single-creator vote would close the session out from under participants
    # still deciding whether to join.
    if not deadline_fired and any(
        p.status == GameSessionParticipantState.PENDING for p in session.participants
    ):
        return

    accepted_users = [
        p.user_id
        for p in session.participants
        if p.status == GameSessionParticipantState.ACCEPTED
    ]
    if not accepted_users:
        # Nobody is going to play: everyone declined (creator included) or the
        # pending invitees were just auto-declined at the deadline. Leaving it in
        # VOTING kept it open forever and the scheduler re-picked it on every
        # tick (F1-18). No notification: every participant has declined.
        await gamesessions_repo.cancel_session(session_id)
        logger.info(
            "Game session %(SessionId)s cancelled: nobody accepted",
            {"SessionId": str(session_id)},
            extra={"DeadlineExpired": deadline_fired},
        )
        return

    if not deadline_fired:
        if session.date_poll:
            voted_users = {v.user_id for v in session.date_poll.votes}
            if not all(u in voted_users for u in accepted_users):
                return
        if session.game_poll:
            voted_users = {v.user_id for v in session.game_poll.votes}
            if not all(u in voted_users for u in accepted_users):
                return

    date_winners = tally_winners(session.date_poll) if session.date_poll else set()
    game_winners = tally_winners(session.game_poll) if session.game_poll else set()

    has_tie = len(date_winners) > 1 or len(game_winners) > 1
    if has_tie:
        await gamesessions_repo.move_to_tie_break(session_id)
        logger.info(
            "Game session %(SessionId)s moved to tie-break",
            {"SessionId": str(session_id)},
            extra={
                "DateTie": len(date_winners) > 1,
                "GameTie": len(game_winners) > 1,
                "DeadlineExpired": deadline_fired,
            },
        )
        if notifications_repo and playgroups_repo:
            group = await playgroups_repo.get_by_id(session.play_group_id)
            if group:
                await notify_group_admins_tie_break(session, group, notifications_repo)
        return

    final_date = session.fixed_date
    final_game = session.fixed_boardgame_id
    if session.date_poll and date_winners:
        final_date = resolve_date_option(next(iter(date_winners)), session.date_poll)
    if session.game_poll and game_winners:
        final_game = resolve_game_option(next(iter(game_winners)), session.game_poll)

    if final_date is None:
        raise Exception("There is not a defined final date")
    if final_game is None:
        raise Exception("There is not a defined final game")

    game_obj = await boardgames_repo.get_by_id(final_game)
    game_name = game_obj.canonical_name if game_obj else None
    closed_summary = build_summary(group_name, GameSessionState.CLOSED, game_name)
    await gamesessions_repo.close_session(
        session_id, final_date, final_game, summary=closed_summary
    )
    logger.info(
        "Game session %(SessionId)s closed (%(Trigger)s)",
        {"SessionId": str(session_id), "Trigger": "deadline" if deadline_fired else "all voted"},
        extra={"BoardgameId": str(final_game)},
    )
    if notifications_repo:
        closed_session = await gamesessions_repo.get_by_id(session_id)
        if closed_session:
            await notify_session_participants(
                closed_session,
                notifications_repo,
                NotificationType.SESSION_CLOSED,
                "Game Session Scheduled",
                f"Session finalized: {game_name or 'TBA'}",
            )


async def withdraw_from_group_sessions(
    group_id: uuid.UUID,
    group_name: str,
    user_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    *,
    gamesessions_repo: GameSessionsRepository,
    playgroups_repo: PlaygroupRepository,
    boardgames_repo: BoardgamesRepository,
    notifications_repo: NotificationsRepository,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> None:
    """Called after `user_id` left or was removed from the group (F1-19).

    In every session of the group that is still open (PROPOSED, VOTING,
    TIE_BREAK) the user becomes `declined` and their votes are dropped; VOTING
    sessions are re-evaluated, since this may complete the closure gate.
    Closed and cancelled sessions are history and stay untouched.
    """
    sessions = await gamesessions_repo.find_all(
        GameSessionFilter(user_id=user_id, group_id=group_id), limit=1000
    )
    for session in sessions:
        if not await gamesessions_repo.withdraw_participant(session.id, user_id):
            continue
        if session.status == GameSessionState.VOTING:
            await check_and_close_session(
                session.id, gamesessions_repo, boardgames_repo, group_name,
                playgroups_repo=playgroups_repo, notifications_repo=notifications_repo,
            )
        await schedule_session_reconcile(
            session.id, background_tasks,
            gamesessions_repo, playgroups_repo, boardgames_repo,
        )


async def reconcile_if_deadline_expired(
    session,
    gamesessions_repo: GameSessionsRepository,
    boardgames_repo: BoardgamesRepository,
    playgroups_repo: PlaygroupRepository,
    notifications_repo: NotificationsRepository,
):
    """If the session is still VOTING but its deadline has passed, drive the
    closure evaluation now. This is the read-path fallback for deadline
    enforcement — a background scheduler would eliminate the need to wait for
    a read."""
    if session.status != GameSessionState.VOTING or not deadline_expired(session):
        return None
    group = await playgroups_repo.get_by_id(session.play_group_id)
    group_name = group.name if group else ""
    await check_and_close_session(
        session.id, gamesessions_repo, boardgames_repo, group_name,
        playgroups_repo=playgroups_repo, notifications_repo=notifications_repo,
    )
    return await gamesessions_repo.get_by_id(session.id)
