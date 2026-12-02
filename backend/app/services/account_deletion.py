"""Deletion of a user account and of everything that is theirs (F6-06).

Runs inside the request's unit of work (docs/ARCHITECTURE.md): if anything
fails, nothing is deleted. Google is called first, best effort, and a failure
there never stops the deletion.

What happens to what they leave in shared places:
- group where they were the only member: the group and its sessions go;
- group with other members: they leave it; if they were the only admin, the
  longest-standing member becomes admin and takes over the group and the
  sessions they created (also in the groups they had left earlier: an admin
  of the group takes the sessions);
- their open sessions (proposed, voting, tie-break) are cancelled and the
  participants are told; closed and cancelled ones stay as the group's
  history, without them;
- open sessions created by others lose them as a participant, and a session
  that was only waiting for their vote is re-evaluated.
"""
import logging

from fastapi import BackgroundTasks

from app.services.game_session_service import (
    check_and_close_session,
    notify_session_participants,
    schedule_session_reconcile,
)
from app.helpers import google_calendar_service
from app.models.user import UserResponse
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.email_verification_repository import (
    EmailVerificationRepository,
)
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.abstractions.notifications_repository import NotificationsRepository
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.game_session_repo import GameSessionFilter, GameSessionState
from app.repositories.models.notification_repo import NotificationType
from app.repositories.models.playgroup_repo import PlayGroupMemberRole
from app.repositories.models.user_repo import OAuthProvider

logger = logging.getLogger(__name__)

_OPEN_STATES = (
    GameSessionState.PROPOSED,
    GameSessionState.VOTING,
    GameSessionState.TIE_BREAK,
)
_LIMIT = 1000


async def delete_account(
    user: UserResponse,
    *,
    delete_google_calendar: bool,
    background_tasks: BackgroundTasks,
    users_repo: UserRepository,
    user_libraries_repo: UserLibrariesRepository,
    playgroups_repo: PlaygroupRepository,
    gamesessions_repo: GameSessionsRepository,
    boardgames_repo: BoardgamesRepository,
    notifications_repo: NotificationsRepository,
    oauth_tokens_repo: OAuthTokenRepository,
    email_verification_repo: EmailVerificationRepository,
) -> None:
    user_id = user.id

    # Google first: after the deletion the tokens are gone
    if delete_google_calendar:
        await google_calendar_service.delete_calendar(user_id, users_repo, oauth_tokens_repo)
    await google_calendar_service.revoke_google_access(user_id, oauth_tokens_repo)

    counts = {"GroupsDeleted": 0, "GroupsHandedOver": 0, "SessionsCancelled": 0}
    for group in await playgroups_repo.get_user_playgroups(user_id, limit=_LIMIT):
        if all(m.user_id == user_id for m in group.members):
            await _delete_group(group.id, playgroups_repo, gamesessions_repo)
            counts["GroupsDeleted"] += 1
            continue

        was_only_admin = not any(
            m.role == PlayGroupMemberRole.ROLE_ADMIN and m.user_id != user_id
            for m in group.members
        )
        if await playgroups_repo.erase_user(group.id, user_id) is None:
            # the others left meanwhile: nobody is left
            await _delete_group(group.id, playgroups_repo, gamesessions_repo)
            counts["GroupsDeleted"] += 1
        elif was_only_admin:
            counts["GroupsHandedOver"] += 1

    # The sessions of every group, also of those they left in the past: their
    # entry stays in the history (F1-19).
    sessions = await gamesessions_repo.find_all(
        GameSessionFilter(user_id=user_id, include_closed=True), limit=_LIMIT
    )
    # The creator is always among the participants, but the foreign key on
    # `created_by` would refuse the deletion of the user if one were not (F4-14):
    # those sessions are handed over too.
    already = {s.id for s in sessions}
    sessions += [
        s for s in await gamesessions_repo.find_created_by(user_id, _LIMIT) if s.id not in already
    ]
    for session in sessions:
        current = await playgroups_repo.get_by_id(session.play_group_id)
        if current is None or not current.members:
            continue
        admins = [m for m in current.members if m.role == PlayGroupMemberRole.ROLE_ADMIN]
        new_owner = (admins or current.members)[0].user_id

        cancel = session.created_by == user_id and session.status in _OPEN_STATES
        if cancel:
            await gamesessions_repo.cancel_session(session.id)
            await notify_session_participants(
                session,
                notifications_repo,
                NotificationType.SESSION_CANCELLED,
                "Game Session Cancelled",
                f"A game session in {current.name} you were part of has been cancelled",
                exclude_user_id=user_id,
            )
            counts["SessionsCancelled"] += 1
        await gamesessions_repo.erase_user(session.id, user_id, new_owner)
        if session.status == GameSessionState.VOTING and not cancel:
            await check_and_close_session(
                session.id, gamesessions_repo, boardgames_repo, current.name,
                playgroups_repo=playgroups_repo, notifications_repo=notifications_repo,
            )
        await schedule_session_reconcile(
            session.id, background_tasks,
            gamesessions_repo, playgroups_repo, boardgames_repo,
        )

    # invitations and `created_by` of the groups they had left, empty groups
    for group_id in await playgroups_repo.scrub_user_traces(user_id):
        await _delete_group(group_id, playgroups_repo, gamesessions_repo)
        counts["GroupsDeleted"] += 1

    await notifications_repo.delete_for_user(user_id)
    await email_verification_repo.delete_by_email(user.email)
    await user_libraries_repo.delete(user_id)
    await oauth_tokens_repo.delete(user_id, OAuthProvider.GOOGLE.value)
    await users_repo.delete(user_id)

    # no id, email or nickname: docs/LOGGING.md
    logger.info(
        "Account deleted: %(GroupsDeleted)d groups deleted, %(GroupsHandedOver)d handed over, "
        "%(SessionsCancelled)d sessions cancelled",
        counts,
    )


async def _delete_group(
    group_id,
    playgroups_repo: PlaygroupRepository,
    gamesessions_repo: GameSessionsRepository,
) -> None:
    await gamesessions_repo.delete_by_group(group_id)
    await playgroups_repo.delete(group_id)


def is_confirmation_valid(user: UserResponse, confirm_nickname: str) -> bool:
    """The user must type their own nickname (as it is, case included)."""
    return confirm_nickname.strip() == user.nickname


