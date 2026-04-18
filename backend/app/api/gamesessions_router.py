from datetime import datetime
from typing import List, Literal
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user
from app.helpers import google_calendar_service

from app.models.gamesession import (
    AddDateOptionRequest,
    AddGameOptionRequest,
    GameSessionCreateRequest,
    GameSessionResponse,
    ParticipantResponse,
    VoteRequest,
)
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
from app.models.user import UserResponse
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

# Helper


def _truncate_group_name(name: str) -> str:
    return name[:12] + "..." if len(name) > 15 else name


def _build_summary(group_name: str, status: GameSessionState, game_name: str | None = None) -> str:
    short = _truncate_group_name(group_name)
    if game_name:
        return f"{short} - {_truncate_group_name(game_name)}"
    return f"{short} - Game Session - {status.value.capitalize()}"


async def _schedule_session_reconcile(
    session_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    gamesessions_repo: GameSessionsRepository,
    playgroups_repo: PlaygroupRepository,
    boardgames_repo: BoardgamesRepository,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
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


async def check_and_close_session(
    session_id: uuid.UUID,
    gamesessions_repo: GameSessionsRepository,
    boardgames_repo: BoardgamesRepository,
    group_name: str,
):
    """Check if session should be closed and finalize if so."""
    session = await gamesessions_repo.get_by_id(session_id)
    if not session or session.status != GameSessionState.VOTING:
        return

    # TODO: Change logic. The session could not finalize if all users have not accepted
    # TODO: insert automatic rejection when the deadline is reached
    accepted_users = [
        p.user_id
        for p in session.participants
        if p.status == GameSessionParticipantState.ACCEPTED
    ]
    if not accepted_users:
        return

    # Check if all accepted users have voted on all polls
    all_voted = True

    if session.date_poll:
        voted_users = {v.user_id for v in session.date_poll.votes}
        if not all(u in voted_users for u in accepted_users):
            all_voted = False

    if session.game_poll:
        voted_users = {v.user_id for v in session.game_poll.votes}
        if not all(u in voted_users for u in accepted_users):
            all_voted = False

    if all_voted:
        # Determine winners and close
        final_date = session.fixed_date
        final_game = session.fixed_boardgame_id

        if session.date_poll:
            # Count votes and pick winner
            date_vote_counts: dict[uuid.UUID, int] = {}
            for v in session.date_poll.votes:
                date_vote_counts[v.option_id] = date_vote_counts.get(v.option_id, 0) + 1
            if date_vote_counts:
                winner_date_id = max(
                    date_vote_counts, key=lambda k: date_vote_counts[k]
                )
                winner_date_opt = next(
                    (o for o in session.date_poll.options if o.id == winner_date_id),
                    None,
                )
                if winner_date_opt:
                    # Don't re-combine with time.min: the poll option's `date`
                    # is already a full datetime anchored to the submitter's
                    # local midnight (as UTC). datetime.combine(dt, time.min)
                    # would strip the UTC offset and shift the calendar day
                    # backward for clients east of UTC.
                    if winner_date_opt.time:
                        final_date = datetime.combine(
                            winner_date_opt.date, winner_date_opt.time
                        )
                    else:
                        final_date = winner_date_opt.date

        if session.game_poll:
            # Count votes and pick winner
            game_vote_counts: dict[uuid.UUID, int] = {}
            for v in session.game_poll.votes:
                game_vote_counts[v.option_id] = game_vote_counts.get(v.option_id, 0) + 1
            if game_vote_counts:
                winner_game_id = max(
                    game_vote_counts, key=lambda k: game_vote_counts[k]
                )
                winner_game_opt = next(
                    (o for o in session.game_poll.options if o.id == winner_game_id),
                    None,
                )
                if winner_game_opt:
                    final_game = winner_game_opt.boardgame_id
        if final_date == None:
            raise Exception("There is not a defined final date")
        if final_game == None:
            raise Exception("There is not a defined final game")
        game_name: str | None = None
        game_obj = await boardgames_repo.get_by_id(final_game)
        if game_obj:
            game_name = game_obj.canonical_name
        closed_summary = _build_summary(group_name, GameSessionState.CLOSED, game_name)
        await gamesessions_repo.close_session(session_id, final_date, final_game, summary=closed_summary)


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
            if str(m.user_id) in invited_set or m.user_id == current_user_id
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
                    boardgame_id=uuid.UUID(opt.boardgame_id),
                    expansion_ids=[uuid.UUID(eid) for eid in opt.expansion_ids],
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
        fixed_expansion_ids=[uuid.UUID(eid) for eid in data.fixed_expansion_ids],
        final_date=(
            data.fixed_date
            if date_selection_type == GameSessionSelectionType.FIXED and data.fixed_date
            else None
        ),
        final_boardgame_id=final_boardgame_id if final_boardgame_id else None,
        summary=_build_summary(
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

    await _schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        users_repo, oauth_tokens_repo,
    )

    return GameSessionResponse.model_validate(gamesession.model_dump())


@gamesessions_router.get("/", response_model=List[GameSessionResponse])
async def get_gamesessions(
    group_id: uuid.UUID | None = None,
    status: GameSessionState | None = None,
    include_closed: bool = False,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):

    filters = GameSessionFilter(
        user_id=current_user.id,
        group_id=group_id,
        status=status,
        include_closed=include_closed,
    )

    sessions = await gamesessions_repo.find_all(filters, 100)

    # Keep only sessions whose group still exists AND the current user is still a member
    user_id_uuid = uuid.UUID(str(current_user.id))
    group_ids = {s.play_group_id for s in sessions if s.play_group_id}
    visible_groups: set[uuid.UUID] = set()
    for gid in group_ids:
        group = await playgroups_repo.get_by_id(gid)
        if group and any(m.user_id == user_id_uuid for m in group.members):
            visible_groups.add(gid)

    sessions = [s for s in sessions if s.play_group_id in visible_groups]

    return [GameSessionResponse.model_validate(item) for item in sessions]


@gamesessions_router.get("/{session_id}", response_model=GameSessionResponse)
async def get_gamesession(
    session_id: str,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    session = await gamesessions_repo.get_by_id(uuid.UUID(session_id))
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if not any(p.user_id == current_user.id for p in session.participants):
        raise HTTPException(status_code=403, detail="Not a participant of this session")
    return GameSessionResponse.model_validate(session)


@gamesessions_router.post("/{session_id}/respond")
async def respond_to_session(
    session_id: str,
    response: ParticipantResponse,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session_id_uuid = uuid.UUID(session_id)
    session = await gamesessions_repo.get_by_id(session_id_uuid)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")

    participant = next(
        (p for p in session.participants if p.user_id == current_user.id), None
    )
    if not participant:
        raise HTTPException(status_code=403, detail="Not a participant of this session")

    await gamesessions_repo.update_session_status_response(
        session.id, current_user.id, response.status
    )

    # Check if all have responded
    updated = await gamesessions_repo.get_by_id(session_id_uuid)
    if updated == None:
        raise HTTPException(404, "GameSession not found")

    all_responded = all(p.status != "pending" for p in updated.participants)

    if all_responded and updated.status == GameSessionState.VOTING:
        group = await playgroups_repo.get_by_id(session.play_group_id)
        group_name = group.name if group else ""
        await check_and_close_session(session_id_uuid, gamesessions_repo, boardgames_repo, group_name)

    await _schedule_session_reconcile(
        session_id_uuid, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        users_repo, oauth_tokens_repo,
    )

    return {"message": "Response recorded"}


@gamesessions_router.post("/{session_id}/vote/date")
async def vote_date(
    session_id: uuid.UUID,
    vote: VoteRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session.status != GameSessionState.VOTING:
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.date_poll:
        raise HTTPException(status_code=400, detail="No date poll for this session")

    user_id_uuid = current_user.id
    # Remove existing votes
    await gamesessions_repo.remove_session_date_vote(session_id, user_id_uuid)

    # Add new votes
    for option_id in vote.option_ids:
        await gamesessions_repo.add_session_date_vote(
            session_id, user_id_uuid, option_id
        )

    group = await playgroups_repo.get_by_id(session.play_group_id)
    group_name = group.name if group else ""
    await check_and_close_session(session_id, gamesessions_repo, boardgames_repo, group_name)

    await _schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        users_repo, oauth_tokens_repo,
    )
    return {"message": "Vote recorded"}


@gamesessions_router.post("/{session_id}/vote/game")
async def vote_game(
    session_id: uuid.UUID,
    vote: VoteRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session.status != GameSessionState.VOTING:
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.game_poll:
        raise HTTPException(status_code=400, detail="No game poll for this session")

    current_user_id_uuid = current_user.id
    # Remove existing votes
    await gamesessions_repo.remove_session_game_vote(session_id, current_user_id_uuid)

    # Add new votes
    for option_id in vote.option_ids:
        expansion_ids = (vote.expansion_votes or {}).get(str(option_id), [])
        await gamesessions_repo.add_session_game_vote(
            session_id, current_user_id_uuid, option_id, expansion_ids
        )

    group = await playgroups_repo.get_by_id(session.play_group_id)
    group_name = group.name if group else ""
    await check_and_close_session(session_id, gamesessions_repo, boardgames_repo, group_name)

    await _schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        users_repo, oauth_tokens_repo,
    )
    # todo: create VoteGameResponse
    return {"message": "Vote recorded"}


@gamesessions_router.patch("/{session_id}/cancel")
async def cancel_session(
    session_id: str,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    session_id_uuid = uuid.UUID(session_id)
    current_user_id_uuid = current_user.id

    session = await gamesessions_repo.get_by_id(session_id_uuid)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session.created_by != current_user_id_uuid:
        raise HTTPException(status_code=403, detail="Only creator can cancel session")

    await gamesessions_repo.cancel_session(session_id_uuid)

    # Notify participants
    for p in session.participants:
        if p.user_id != current_user_id_uuid:
            # todo: TO COMPLETE. Change type with notifications from repository
            notification = NewNotificationDb(
                created_at=now_iso(),
                data=NotificationDataDb(group_id=None, session_id=session_id_uuid),
                id=generate_uuid(),
                message="A game session you were part of has been cancelled",
                notification_type=NotificationType.SESSION_CANCELLED,
                title="Game Session Cancelled",
                read=False,
                user_id=current_user_id_uuid,
            )
            await notifications_repo.create_new_notification(notification)
            # await notifications_repo.create_new_notification(
            #     p.user_id,
            #     "session_cancelled",
            #     "Game Session Cancelled",
            #     "A game session you were part of has been cancelled",
            #     {"session_id": session_id},
            # )

    await _schedule_session_reconcile(
        session_id_uuid, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        users_repo, oauth_tokens_repo,
    )

    # todo: create VoteGameResponse
    return {"message": "Session cancelled"}


# ==================== POLL OPTION MANAGEMENT (admin only) ====================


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
    member = next((m for m in group.members if m.user_id == current_user_id), None)
    if not member or member.role != PlayGroupMemberRole.ROLE_ADMIN:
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
    await _schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        users_repo, oauth_tokens_repo,
    )
    return GameSessionResponse.model_validate(updated)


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
    await _schedule_session_reconcile(
        session_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        users_repo, oauth_tokens_repo,
    )
    return GameSessionResponse.model_validate(updated)


@gamesessions_router.post("/{session_id}/poll/game/options", response_model=GameSessionResponse)
async def add_game_poll_option(
    session_id: uuid.UUID,
    body: AddGameOptionRequest,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    await _require_group_admin(session_id, current_user.id, gamesessions_repo, playgroups_repo)
    new_option = GameOptionDb(id=generate_uuid(), boardgame_id=body.boardgame_id, expansion_ids=body.expansion_ids)
    await gamesessions_repo.add_game_poll_option(session_id, new_option)
    updated = await gamesessions_repo.get_by_id(session_id)
    return GameSessionResponse.model_validate(updated)


@gamesessions_router.delete("/{session_id}/poll/game/options/{option_id}", response_model=GameSessionResponse)
async def remove_game_poll_option(
    session_id: uuid.UUID,
    option_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    await _require_group_admin(session_id, current_user.id, gamesessions_repo, playgroups_repo)
    try:
        await gamesessions_repo.remove_game_poll_option(session_id, option_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    updated = await gamesessions_repo.get_by_id(session_id)
    return GameSessionResponse.model_validate(updated)


# ==================== AVAILABLE GAMES FOR SESSION ====================
@gamesessions_router.get("/available-games/{group_id}")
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
        return []

    boardgame_filter = BoardGameFilter(game_ids=list(game_ownership.keys()))
    games = await boardgames_repo.find_all(boardgame_filter, 500)

    # Build user_id -> {nickname, preferred_color} — group color, fallback to user global color
    member_color_map: dict[uuid.UUID, dict] = {}
    for member in playgroup.members:
        user = await users_repo.get_by_id(member.user_id)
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
            }
        )

    # Sort: compatible first, then best, then alphabetically
    result.sort(
        key=lambda x: (x["incompatible"], not x["is_best"], x["canonical_name"])
    )

    return {"group_size": group_size, "games": result}
