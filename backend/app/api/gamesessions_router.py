from datetime import datetime
import logging
from typing import List, Literal
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user

from app.models.boardgame import AvailableGameResponse, AvailableGamesResponse
from app.models.gamesession import (
    AddDateOptionRequest,
    AddGameOptionRequest,
    ForceCloseRequest,
    GameSessionCreateRequest,
    GameSessionResponse,
    ParticipantResponse,
    VoteRequest,
)
from app.helpers.helper_game_service import normalize_game_name
from app.helpers.helper_service import generate_uuid, now_iso
from app.dependencies import (
    get_boardgames_repository,
    get_gamesessions_repository,
    get_oauth_token_repository,
    get_playgroups_repository,
    get_user_libraries_repository,
    get_notifications_repository,
    get_user_repository,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.notifications_repository import (
    NotificationsRepository,
)
from app.repositories.abstractions.user_repository import UserRepository
from app.helpers.member_profiles import session_response, session_responses
from app.models.common import MessageResponse
from app.models.user import UserResponse
from app.services.game_session_service import (
    build_summary,
    check_and_close_session,
    notify_session_participants,
    reconcile_if_deadline_expired,
    resolve_date_option,
    resolve_game_option,
    schedule_session_reconcile,
)
from app.repositories.models.notification_repo import (
    NewNotificationDb,
    NotificationDataDb,
    NotificationType,
)
from app.repositories.models.game_session_repo import (
    DateOptionDb,
    DatePollDb,
    GameOptionDb,
    GamePollDb,
    GameSessionCreateDb,
    GameSessionFilter,
    GameSessionParticipantState,
    GameSessionState,
    GameSessionSelectionType,
    SessionParticipantDb,
)
from app.repositories.models.playgroup_repo import PlayGroupMemberRole
from app.repositories.models.boardgame_repo import BoardGameFilter, RecommendType

gamesessions_router = APIRouter(prefix="/gamesessions", tags=["gamesessions"])

logger = logging.getLogger(__name__)

# Helper


def _require_accepted_participant(session, user_id: uuid.UUID) -> None:
    """Only participants who accepted the invitation may vote (403 otherwise).
    Mirrors the frontend `canVote` rule in GameSessionDetailPage."""
    participant = next((p for p in session.participants if p.user_id == user_id), None)
    if not participant:
        raise HTTPException(status_code=403, detail="Not a participant of this session")
    if participant.status != GameSessionParticipantState.ACCEPTED:
        raise HTTPException(
            status_code=403, detail="Accept the session invitation before voting"
        )


async def _require_current_member(
    session, user_id: uuid.UUID, playgroups_repo: PlaygroupRepository
) -> None:
    """Participants who left or were removed from the group keep their entry
    in `participants` (closed sessions are history), so session endpoints must
    also check the current membership (403 otherwise) — F1-19."""
    group = await playgroups_repo.get_by_id(session.play_group_id)
    if not group or not any(m.user_id == user_id for m in group.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")


def _validated_option_ids(option_ids: list[uuid.UUID], poll) -> list[uuid.UUID]:
    """Deduplicate (keeping order) and reject ids that are not options of `poll`.

    Without deduplication `[A, A, A]` counted as three votes for A; an unknown
    id later made the closure tally fail with a 500.
    """
    unique_ids = list(dict.fromkeys(option_ids))
    valid_ids = {o.id for o in poll.options}
    unknown = [str(oid) for oid in unique_ids if oid not in valid_ids]
    if unknown:
        raise HTTPException(
            status_code=400, detail=f"Unknown poll option(s): {', '.join(unknown)}"
        )
    return unique_ids


def _validated_game_votes(
    option_ids: list[uuid.UUID],
    expansion_votes: dict[str, list[uuid.UUID]] | None,
    game_poll,
) -> list[tuple[uuid.UUID, list[uuid.UUID]]]:
    """Pair each voted option with its expansion votes.

    Expansion votes are only allowed for options the user voted for, and only
    for expansions offered by that option.
    """
    expansion_votes = expansion_votes or {}
    voted = {str(oid) for oid in option_ids}
    stray = [key for key in expansion_votes if key not in voted]
    if stray:
        raise HTTPException(
            status_code=400,
            detail=f"Expansion votes for options not voted: {', '.join(stray)}",
        )

    options_by_id = {o.id: o for o in game_poll.options}
    votes: list[tuple[uuid.UUID, list[uuid.UUID]]] = []
    for option_id in option_ids:
        expansion_ids = list(dict.fromkeys(expansion_votes.get(str(option_id), [])))
        allowed = set(options_by_id[option_id].expansion_ids or [])
        invalid = [str(eid) for eid in expansion_ids if eid not in allowed]
        if invalid:
            raise HTTPException(
                status_code=400,
                detail=f"Expansion(s) not offered by option {option_id}: {', '.join(invalid)}",
            )
        votes.append((option_id, expansion_ids))
    return votes


# ==================== GAMESESSION ENDPOINTS ====================


@gamesessions_router.post("/", response_model=GameSessionResponse)
async def create_gamesession(
    data: GameSessionCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    # Verify play group exists and user is member
    play_group_id = data.play_group_id
    current_user_id = current_user.id
    session_id = generate_uuid()

    playgroup = await playgroups_repo.get_by_id(play_group_id)

    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(m.user_id == current_user_id for m in playgroup.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")

    # Initialize participants from group members (optionally filtered by invited_user_ids)
    members_to_invite = playgroup.members
    if data.invited_user_ids is not None:
        invited_set = set(data.invited_user_ids)
        members_to_invite = [
            m for m in playgroup.members
            if m.user_id in invited_set or m.user_id == current_user_id
        ]
    participants = [
        SessionParticipantDb(
            user_id=member.user_id,
            status=(
                GameSessionParticipantState.ACCEPTED
                if member.user_id == current_user_id
                else GameSessionParticipantState.PENDING
            ),
            responded_at=now_iso() if member.user_id == current_user_id else None,
        )
        for member in members_to_invite
    ]

    # Build date poll if needed
    date_poll = None
    if data.date_selection_type == "poll" and data.date_options:
        date_poll = DatePollDb(
            id=generate_uuid(),
            poll_type="date",
            options=[
                DateOptionDb(
                    id=generate_uuid(),
                    date=opt.date,
                    time=opt.time if opt.time else None,
                )
                for opt in data.date_options
            ],
        )

    # Build game poll if needed
    game_poll = None
    if data.game_selection_type == "poll" and data.game_options:
        game_poll = GamePollDb(
            id=generate_uuid(),
            poll_type="boardgame",
            options=[
                GameOptionDb(
                    id=generate_uuid(),
                    boardgame_id=opt.boardgame_id,
                    expansion_ids=list(opt.expansion_ids),
                )
                for opt in data.game_options
            ],
        )

    date_selection_type = GameSessionSelectionType(data.date_selection_type)
    game_selection_type = GameSessionSelectionType(data.game_selection_type)
    fixed_boardgame_id = data.fixed_boardgame_id
    final_boardgame_id = (
        fixed_boardgame_id
        if game_selection_type == GameSessionSelectionType.FIXED
        else None
    )
    _fixed_game_name: str | None = None
    if fixed_boardgame_id:
        _fixed_game_obj = await boardgames_repo.get_by_id(fixed_boardgame_id)
        if _fixed_game_obj:
            _fixed_game_name = _fixed_game_obj.canonical_name
    gamesession = GameSessionCreateDb(
        id=session_id,
        play_group_id=play_group_id,
        created_by=current_user_id,
        status=(
            GameSessionState.VOTING
            if (date_poll or game_poll)
            else GameSessionState.PROPOSED
        ),
        deadline=data.deadline if data.deadline else None,
        participants=participants,
        date_selection_type=date_selection_type,
        fixed_date=data.fixed_date if data.fixed_date else None,
        date_poll=date_poll,
        game_poll=game_poll,
        game_selection_type=game_selection_type,
        fixed_boardgame_id=fixed_boardgame_id,
        fixed_expansion_ids=list(data.fixed_expansion_ids),
        final_date=(
            data.fixed_date
            if date_selection_type == GameSessionSelectionType.FIXED and data.fixed_date
            else None
        ),
        final_boardgame_id=final_boardgame_id if final_boardgame_id else None,
        summary=build_summary(
            playgroup.name,
            GameSessionState.VOTING if (date_poll or game_poll) else GameSessionState.PROPOSED,
            game_name=_fixed_game_name,
        ),
        created_at=now_iso(),
    )

    await gamesessions_repo.create(gamesession)

    # Send notifications to participants
    for p in participants:
        if p.user_id != current_user_id:
            notification = NewNotificationDb(
                id=generate_uuid(),
                user_id=p.user_id,
                notification_type=NotificationType.SESSION_INVITE,
                title="New Game Session",
                created_at=now_iso(),
                message=f"You've been invited to a game session in {playgroup.name}",
                read=False,
                data=NotificationDataDb(group_id=play_group_id, session_id=session_id),
            )
            await notifications_repo.create_new_notification(notification)

    await schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
    )

    created = await gamesessions_repo.get_by_id(session_id)
    return await session_response(created, users_repo, playgroups_repo)


@gamesessions_router.get("/", response_model=List[GameSessionResponse])
async def get_gamesessions(
    group_id: uuid.UUID | None = None,
    status: GameSessionState | None = None,
    include_closed: bool = False,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):

    filters = GameSessionFilter(
        user_id=current_user.id,
        group_id=group_id,
        status=status,
        include_closed=include_closed,
    )

    sessions = await gamesessions_repo.find_all(filters, 100)

    reconciled: list = []
    for s in sessions:
        updated = await reconcile_if_deadline_expired(
            s, gamesessions_repo, boardgames_repo, playgroups_repo, notifications_repo,
        )
        reconciled.append(updated or s)
    sessions = reconciled

    # Keep only sessions whose group still exists AND the current user is still a member
    user_id_uuid = uuid.UUID(str(current_user.id))
    group_ids = {s.play_group_id for s in sessions if s.play_group_id}
    visible_groups: set[uuid.UUID] = set()
    for gid in group_ids:
        group = await playgroups_repo.get_by_id(gid)
        if group and any(m.user_id == user_id_uuid for m in group.members):
            visible_groups.add(gid)

    sessions = [s for s in sessions if s.play_group_id in visible_groups]

    return await session_responses(sessions, users_repo, playgroups_repo)


@gamesessions_router.get("/{session_id}", response_model=GameSessionResponse)
async def get_gamesession(
    session_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if not any(p.user_id == current_user.id for p in session.participants):
        raise HTTPException(status_code=403, detail="Not a participant of this session")
    await _require_current_member(session, current_user.id, playgroups_repo)
    refreshed = await reconcile_if_deadline_expired(
        session, gamesessions_repo, boardgames_repo, playgroups_repo, notifications_repo,
    )
    return await session_response(refreshed or session, users_repo, playgroups_repo)


@gamesessions_router.post("/{session_id}/respond", response_model=MessageResponse)
async def respond_to_session(
    session_id: uuid.UUID,
    response: ParticipantResponse,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session_id_uuid = session_id
    session = await gamesessions_repo.get_by_id(session_id_uuid)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")

    participant = next(
        (p for p in session.participants if p.user_id == current_user.id), None
    )
    if not participant:
        raise HTTPException(status_code=403, detail="Not a participant of this session")
    await _require_current_member(session, current_user.id, playgroups_repo)
    if session.status in (GameSessionState.CLOSED, GameSessionState.CANCELLED):
        raise HTTPException(
            status_code=409,
            detail=f"Session is {session.status.value}: responses are no longer accepted",
        )
    if response.status == GameSessionParticipantState.PENDING:
        raise HTTPException(status_code=400, detail="Respond with accepted or declined")

    if response.status == GameSessionParticipantState.DECLINED:
        # Someone who is not coming must not decide date or game: drop their
        # votes together with the status change (F1-20).
        await gamesessions_repo.withdraw_participant(session.id, current_user.id)
    else:
        await gamesessions_repo.update_session_status_response(
            session.id, current_user.id, response.status
        )

    # Check if all have responded
    updated = await gamesessions_repo.get_by_id(session_id_uuid)
    if updated is None:
        raise HTTPException(404, "GameSession not found")

    all_responded = all(p.status != "pending" for p in updated.participants)

    if all_responded and updated.status == GameSessionState.VOTING:
        group = await playgroups_repo.get_by_id(session.play_group_id)
        group_name = group.name if group else ""
        await check_and_close_session(
            session_id_uuid, gamesessions_repo, boardgames_repo, group_name,
            playgroups_repo=playgroups_repo, notifications_repo=notifications_repo,
        )

    await schedule_session_reconcile(
        session_id_uuid, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
    )

    return {"message": "Response recorded"}


@gamesessions_router.post("/{session_id}/vote/date", response_model=MessageResponse)
async def vote_date(
    session_id: uuid.UUID,
    vote: VoteRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    _require_accepted_participant(session, current_user.id)
    await _require_current_member(session, current_user.id, playgroups_repo)
    if session.status != GameSessionState.VOTING:
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.date_poll:
        raise HTTPException(status_code=400, detail="No date poll for this session")

    option_ids = _validated_option_ids(vote.option_ids, session.date_poll)
    await gamesessions_repo.replace_session_date_votes(session_id, current_user.id, option_ids)

    group = await playgroups_repo.get_by_id(session.play_group_id)
    group_name = group.name if group else ""
    await check_and_close_session(
        session_id, gamesessions_repo, boardgames_repo, group_name,
        playgroups_repo=playgroups_repo, notifications_repo=notifications_repo,
    )

    await schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
    )
    return {"message": "Vote recorded"}


@gamesessions_router.post("/{session_id}/vote/game", response_model=MessageResponse)
async def vote_game(
    session_id: uuid.UUID,
    vote: VoteRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    _require_accepted_participant(session, current_user.id)
    await _require_current_member(session, current_user.id, playgroups_repo)
    if session.status != GameSessionState.VOTING:
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.game_poll:
        raise HTTPException(status_code=400, detail="No game poll for this session")

    option_ids = _validated_option_ids(vote.option_ids, session.game_poll)
    votes = _validated_game_votes(option_ids, vote.expansion_votes, session.game_poll)
    await gamesessions_repo.replace_session_game_votes(session_id, current_user.id, votes)

    group = await playgroups_repo.get_by_id(session.play_group_id)
    group_name = group.name if group else ""
    await check_and_close_session(
        session_id, gamesessions_repo, boardgames_repo, group_name,
        playgroups_repo=playgroups_repo, notifications_repo=notifications_repo,
    )

    await schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
    )
    # todo: create VoteGameResponse
    return {"message": "Vote recorded"}


@gamesessions_router.patch("/{session_id}/cancel", response_model=MessageResponse)
async def cancel_session(
    session_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session_id_uuid = session_id
    current_user_id_uuid = current_user.id

    session = await gamesessions_repo.get_by_id(session_id_uuid)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session.status == GameSessionState.CANCELLED:
        raise HTTPException(status_code=409, detail="Session is already cancelled")

    group = await playgroups_repo.get_by_id(session.play_group_id)
    is_admin = bool(group and _is_group_admin(group, current_user_id_uuid))
    if not is_admin:
        # The creator may cancel only while still a member of the group (F1-19).
        is_member = bool(group and any(m.user_id == current_user_id_uuid for m in group.members))
        if session.created_by != current_user_id_uuid or not is_member:
            raise HTTPException(status_code=403, detail="Only creator or group admin can cancel session")
        if session.status == GameSessionState.CLOSED:
            raise HTTPException(status_code=409, detail="Closed sessions cannot be cancelled")

    await gamesessions_repo.cancel_session(session_id_uuid)
    logger.info(
        "Game session %(SessionId)s cancelled by %(By)s",
        {"SessionId": str(session_id_uuid), "By": "group admin" if is_admin else "creator"},
    )

    # Notify every other non-declined participant (previously the canceller
    # received one copy per participant and nobody else was notified).
    where = f" in {group.name}" if group else ""
    await notify_session_participants(
        session,
        notifications_repo,
        NotificationType.SESSION_CANCELLED,
        "Game Session Cancelled",
        f"A game session{where} you were part of has been cancelled",
        exclude_user_id=current_user_id_uuid,
    )

    await schedule_session_reconcile(
        session_id_uuid, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
    )

    # todo: create VoteGameResponse
    return {"message": "Session cancelled"}


# ==================== POLL OPTION MANAGEMENT (admin only) ====================


def _is_group_admin(group, user_id: uuid.UUID) -> bool:
    member = next((m for m in group.members if m.user_id == user_id), None)
    return bool(member and member.role == PlayGroupMemberRole.ROLE_ADMIN)


async def _require_group_admin(
    session_id_uuid: uuid.UUID,
    current_user_id: uuid.UUID,
    gamesessions_repo: GameSessionsRepository,
    playgroups_repo: PlaygroupRepository,
):
    """Shared guard: session must exist, be in voting state, and user must be group admin."""
    session = await gamesessions_repo.get_by_id(session_id_uuid)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session.status != GameSessionState.VOTING:
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    group = await playgroups_repo.get_by_id(session.play_group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not _is_group_admin(group, current_user_id):
        raise HTTPException(status_code=403, detail="Only group admins can manage poll options")
    return session


@gamesessions_router.post("/{session_id}/poll/date/options", response_model=GameSessionResponse)
async def add_date_poll_option(
    session_id: uuid.UUID,
    body: AddDateOptionRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    await _require_group_admin(session_id, current_user.id, gamesessions_repo, playgroups_repo)
    new_option = DateOptionDb(id=generate_uuid(), date=body.date, time=body.time)
    await gamesessions_repo.add_date_poll_option(session_id, new_option)
    updated = await gamesessions_repo.get_by_id(session_id)
    await schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
    )
    return await session_response(updated, users_repo, playgroups_repo)


@gamesessions_router.delete("/{session_id}/poll/date/options/{option_id}", response_model=GameSessionResponse)
async def remove_date_poll_option(
    session_id: uuid.UUID,
    option_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    await _require_group_admin(session_id, current_user.id, gamesessions_repo, playgroups_repo)
    try:
        await gamesessions_repo.remove_date_poll_option(session_id, option_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    updated = await gamesessions_repo.get_by_id(session_id)
    await schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
    )
    return await session_response(updated, users_repo, playgroups_repo)


@gamesessions_router.post("/{session_id}/poll/game/options", response_model=GameSessionResponse)
async def add_game_poll_option(
    session_id: uuid.UUID,
    body: AddGameOptionRequest,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    await _require_group_admin(session_id, current_user.id, gamesessions_repo, playgroups_repo)
    new_option = GameOptionDb(id=generate_uuid(), boardgame_id=body.boardgame_id, expansion_ids=body.expansion_ids)
    await gamesessions_repo.add_game_poll_option(session_id, new_option)
    updated = await gamesessions_repo.get_by_id(session_id)
    return await session_response(updated, users_repo, playgroups_repo)


@gamesessions_router.delete("/{session_id}/poll/game/options/{option_id}", response_model=GameSessionResponse)
async def remove_game_poll_option(
    session_id: uuid.UUID,
    option_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    await _require_group_admin(session_id, current_user.id, gamesessions_repo, playgroups_repo)
    try:
        await gamesessions_repo.remove_game_poll_option(session_id, option_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    updated = await gamesessions_repo.get_by_id(session_id)
    return await session_response(updated, users_repo, playgroups_repo)


@gamesessions_router.post("/{session_id}/force-close", response_model=GameSessionResponse)
async def force_close_session(
    session_id: uuid.UUID,
    body: ForceCloseRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session.status not in (GameSessionState.VOTING, GameSessionState.TIE_BREAK):
        raise HTTPException(
            status_code=409,
            detail="Force-close is only available while a session is open for voting",
        )
    group = await playgroups_repo.get_by_id(session.play_group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not _is_group_admin(group, current_user.id):
        raise HTTPException(status_code=403, detail="Only group admins can force-close a session")

    final_date: datetime | None = session.fixed_date
    if session.date_poll:
        if body.date_option_id is None:
            raise HTTPException(status_code=400, detail="date_option_id is required when a date poll is active")
        final_date = resolve_date_option(body.date_option_id, session.date_poll)
        if final_date is None:
            raise HTTPException(status_code=400, detail="date_option_id does not match any poll option")
    if final_date is None:
        raise HTTPException(status_code=400, detail="Session has no date to finalize")

    final_game: uuid.UUID | None = session.fixed_boardgame_id
    if session.game_poll:
        if body.boardgame_option_id is None:
            raise HTTPException(status_code=400, detail="boardgame_option_id is required when a game poll is active")
        final_game = resolve_game_option(body.boardgame_option_id, session.game_poll)
        if final_game is None:
            raise HTTPException(status_code=400, detail="boardgame_option_id does not match any poll option")
    if final_game is None:
        raise HTTPException(status_code=400, detail="Session has no game to finalize")

    game_obj = await boardgames_repo.get_by_id(final_game)
    game_name = game_obj.canonical_name if game_obj else None
    closed_summary = build_summary(group.name, GameSessionState.CLOSED, game_name)
    await gamesessions_repo.close_session(session_id, final_date, final_game, summary=closed_summary)
    logger.info(
        "Game session %(SessionId)s closed (%(Trigger)s)",
        {"SessionId": str(session_id), "Trigger": "forced by admin"},
        extra={"BoardgameId": str(final_game)},
    )

    closed_session = await gamesessions_repo.get_by_id(session_id)
    if closed_session:
        await notify_session_participants(
            closed_session,
            notifications_repo,
            NotificationType.SESSION_CLOSED,
            "Game Session Scheduled",
            f"An admin finalized the session: {game_name or 'TBA'}",
            exclude_user_id=current_user.id,
        )

    await schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
    )

    updated = await gamesessions_repo.get_by_id(session_id)
    return await session_response(updated, users_repo, playgroups_repo)


# ==================== AVAILABLE GAMES FOR SESSION ====================
@gamesessions_router.get("/available-games/{group_id}", response_model=AvailableGamesResponse)
async def get_available_games(
    group_id: uuid.UUID,
    source: Literal["creator", "group"] = "group",
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    playgroup = await playgroups_repo.get_by_id(group_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    # Members only: the response reveals members' libraries and nicknames.
    if not any(m.user_id == current_user.id for m in playgroup.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")

    group_size = len(playgroup.members)

    if source == "creator":
        user_ids = [current_user.id]
    else:
        user_ids = [m.user_id for m in playgroup.members]

    # Build game_id -> list[user_id] ownership map
    libraries = await user_libraries_repo.get_by_user_ids(user_ids, 100) or []
    game_ownership: dict[uuid.UUID, list[uuid.UUID]] = {}
    for lib in libraries:
        for g in lib.games:
            if g.is_visible:
                game_ownership.setdefault(g.boardgame_id, []).append(lib.user_id)

    if not game_ownership:
        # Same shape as the non-empty case: the frontend reads `.games`.
        return AvailableGamesResponse(group_size=group_size, games=[])

    boardgame_filter = BoardGameFilter(game_ids=list(game_ownership.keys()))
    games = await boardgames_repo.find_all(boardgame_filter, 500)

    # Build user_id -> {nickname, preferred_color} — group color, fallback to user global color
    member_color_map: dict[uuid.UUID, dict] = {}
    users = await users_repo.get_by_ids({m.user_id for m in playgroup.members})
    for member in playgroup.members:
        user = users.get(member.user_id)
        member_color_map[member.user_id] = {
            "nickname": user.nickname if user else "?",
            "preferred_color": member.preferred_color
            or (user.preferred_color if user else None),
        }

    result = []
    for game in games:
        incompatible = bool(game.min_players and game.min_players > group_size)

        owner_ids = game_ownership.get(game.id, [])
        other_owners = [
            {
                "user_id": str(uid),
                "nickname": member_color_map.get(uid, {}).get("nickname", "?"),
                "preferred_color": member_color_map.get(uid, {}).get("preferred_color"),
                "is_me": uid == current_user.id,
            }
            for uid in owner_ids
        ]

        result.append(
            {
                **game.model_dump(),
                "incompatible": incompatible,
                "is_best": (game.player_count or {}).get(group_size)
                == RecommendType.BEST,
                "owners": other_owners,
                "edition_group": normalize_game_name(game.canonical_name),
            }
        )

    # Sort: compatible first, then best, then alphabetically
    result.sort(
        key=lambda x: (x["incompatible"], not x["is_best"], x["canonical_name"])
    )

    return AvailableGamesResponse(
        group_size=group_size,
        games=[AvailableGameResponse.model_validate(game) for game in result],
    )
