from datetime import date, datetime, time
from typing import List, Literal, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user

from app.models.gamesession import (
    GameSessionCreateRequest,
    GameSessionResponse,
    ParticipantResponse,
    VoteRequest,
)
from app.helpers.helper_service import generate_id, generate_uuid, now_iso
from app.dependencies import (
    get_boardgames_repository,
    get_gamesessions_repository,
    get_playgroups_repository,
    get_user_libraries_repository,
    get_notifications_repository,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.notifications_repository import (
    NotificationsRepository,
)
from app.models.user import UserResponse
from app.repositories.models.notification import (
    NewNotificationDb,
    NotificationDataDb,
    NotificationType,
)
from app.repositories.models.game_session import (
    DateOptionDb,
    DatePollDb,
    GameOptionDb,
    GamePollDb,
    GameSessionCreateDb,
    GameSessionDb,
    GameSessionFilter,
    GameSessionParticipantState,
    GameSessionState,
    GameSessionSelectionType,
    SessionParticipantDb,
)

gamesessions_router = APIRouter(prefix="/gamesessions", tags=["gamesessions"])

# Helper


async def check_and_close_session(
    session_id: uuid.UUID, gamesessions_repo: GameSessionsRepository
):
    """Check if session should be closed and finalize if so."""
    session = await gamesessions_repo.get_by_id(session_id)
    if not session or session.status != "voting":
        return

    accepted_users = [p.user_id for p in session.participants if p.status == "accepted"]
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
        final_game = session.fixed_board_game_id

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
                    final_date = datetime.combine(
                        winner_date_opt.date, winner_date_opt.time or time.min
                    )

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
                    final_game = winner_game_opt.id
        if final_date == None:
            raise Exception("There is not a defined final date")
        if final_game == None:
            raise Exception("There is not a defined final game")
        await gamesessions_repo.close_session(session_id, final_date, final_game)


# ==================== GAMESESSION ENDPOINTS ====================


@gamesessions_router.post("/", response_model=GameSessionResponse)
async def create_gamesession(
    data: GameSessionCreateRequest,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    # Verify play group exists and user is member
    play_group_id = uuid.UUID(data.play_group_id)
    current_user_id = uuid.UUID(current_user.id)
    session_id = generate_uuid()

    playgroup = await playgroups_repo.get_by_id(play_group_id)

    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(m.user_id == current_user_id for m in playgroup.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")

    # Initialize participants from group members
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
        for member in playgroup.members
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
                    # todo: check if it is correct
                    date=date.fromisoformat(opt.date),
                    time=time.fromisoformat(opt.time) if opt.time else None,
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
                GameOptionDb(id=generate_uuid(), boardgame_id=uuid.UUID(opt))
                for opt in data.game_options
            ],
        )

    date_selection_type = GameSessionSelectionType(data.date_selection_type)
    game_selection_type = GameSessionSelectionType(data.game_selection_type)
    fixed_board_game_id = uuid.UUID(data.fixed_board_game_id)
    final_board_game_id = (
        fixed_board_game_id
        if game_selection_type == GameSessionSelectionType.FIXED
        else None
    )
    gamesession = GameSessionCreateDb(
        id=session_id,
        play_group_id=play_group_id,
        created_by=current_user_id,
        status=(
            GameSessionState.VOTING
            if (date_poll or game_poll)
            else GameSessionState.PROPOSED
        ),
        deadline=datetime.fromisoformat(data.deadline) if data.deadline else None,
        participants=participants,
        date_selection_type=date_selection_type,
        fixed_date=datetime.fromisoformat(data.fixed_date) if data.fixed_date else None,
        date_poll=date_poll,
        game_selection_type=game_selection_type,
        fixed_board_game_id=fixed_board_game_id,
        final_date=(
            datetime.fromisoformat(data.fixed_date)
            if date_selection_type == GameSessionSelectionType.FIXED and data.fixed_date
            else None
        ),
        final_board_game_id=final_board_game_id if final_board_game_id else None,
        created_at=now_iso(),
    )
    # session = {
    #     "id": session_id,
    #     "play_group_id": data.play_group_id,
    #     "created_by":  current_user["id"],
    #     "status":  "voting" if (date_poll or game_poll) else "proposed",
    #     "deadline": data.deadline,
    #     "participants": participants,
    #     "date_selection_type": data.date_selection_type,
    #     "fixed_date": data.fixed_date,
    #     "date_poll": date_poll,
    #     "game_selection_type": data.game_selection_type,
    #     "fixed_board_game_id": data.fixed_board_game_id,
    #     "game_poll": game_poll,
    #     "final_date": data.fixed_date if data.date_selection_type == "fixed" else None,
    #     "final_board_game_id": (
    #         data.fixed_board_game_id if data.game_selection_type == "fixed" else None
    #     ),
    #     "created_at": now_iso(),
    # }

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
            # await notifications_repo.create_new_notification(
            #     p["user_id"],
            #     "session_invite",
            #     "New Game Session",
            #     f"You've been invited to a game session in {group['name']}",
            #     {"session_id": session_id, "group_id": data.play_group_id},
            # )

    return GameSessionResponse.model_validate(gamesession.model_dump())


@gamesessions_router.get("/", response_model=List[GameSessionResponse])
async def get_gamesessions(
    group_id: Optional[str] = None,
    status: Optional[GameSessionState] = None,
    include_closed: bool = False,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):

    filters = GameSessionFilter(
        user_id=uuid.UUID(current_user.id),
        group_id=uuid.UUID(group_id),
        status=status,
        include_closed=include_closed,
    )

    sessions = await gamesessions_repo.find_all(filters, 100)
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
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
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
        session.id, uuid.UUID(current_user.id), response.status
    )

    # Check if all have responded
    updated = await gamesessions_repo.get_by_id(session_id_uuid)
    if updated == None:
        raise HTTPException(404, "GameSession not found")

    all_responded = all(p.status != "pending" for p in updated.participants)

    if all_responded and updated.status == "voting":
        # Auto-close if no polls or all votes in
        await check_and_close_session(session_id_uuid, gamesessions_repo)

    return {"message": "Response recorded"}


@gamesessions_router.post("/{session_id}/vote/date")
async def vote_date(
    session_id: str,
    vote: VoteRequest,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    session_id_uuid = uuid.UUID(session_id)
    session = await gamesessions_repo.get_by_id(session_id_uuid)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session.status != "voting":
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.date_poll:
        raise HTTPException(status_code=400, detail="No date poll for this session")

    user_id_uuid = uuid.UUID(current_user.id)
    # Remove existing vote
    await gamesessions_repo.remove_session_vote(session_id_uuid, user_id_uuid)

    # Add new vote
    await gamesessions_repo.add_session_vote(
        session_id_uuid, user_id_uuid, uuid.UUID(vote.option_id)
    )

    await check_and_close_session(session_id_uuid, gamesessions_repo)
    return {"message": "Vote recorded"}


@gamesessions_router.post("/{session_id}/vote/game")
async def vote_game(
    session_id: str,
    vote: VoteRequest,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    session_id_uuid = uuid.UUID(session_id)
    session = await gamesessions_repo.get_by_id(session_id_uuid)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session.status != "voting":
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.game_poll:
        raise HTTPException(status_code=400, detail="No game poll for this session")

    current_user_id_uuid = uuid.UUID(current_user.id)
    # Remove existing vote
    await gamesessions_repo.remove_session_vote(session_id_uuid, current_user_id_uuid)

    # Add new vote
    await gamesessions_repo.add_session_vote(
        session_id_uuid, current_user_id_uuid, uuid.UUID(vote.option_id)
    )

    await check_and_close_session(session_id_uuid, gamesessions_repo)
    # todo: create VoteGameResponse
    return {"message": "Vote recorded"}


@gamesessions_router.patch("/{session_id}/cancel")
async def cancel_session(
    session_id: str,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    session_id_uuid = uuid.UUID(session_id)
    current_user_id_uuid = uuid.UUID(current_user.id)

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

    # todo: create VoteGameResponse
    return {"message": "Session cancelled"}


# ==================== AVAILABLE GAMES FOR SESSION ====================
@gamesessions_router.get("/available-games/{group_id}")
async def get_available_games(
    group_id: str,
    source: Literal["creator", "group"] = "creator",
    player_count: Optional[int] = None,
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    playgroup_id_uuid = uuid.UUID(group_id)
    current_user_id_uuid = uuid.UUID(current_user.id)

    playgroup = await playgroups_repo.get_by_id(playgroup_id_uuid)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    if source == "creator":
        user_ids = [current_user_id_uuid]
    else:
        user_ids = [m.user_id for m in playgroup.members]

    # Get all games from relevant libraries
    libraries = await user_libraries_repo.get_by_user_ids(user_ids, 100)

    game_ids = set()
    libraries = libraries if libraries is not None else []
    for lib in libraries:
        for g in lib.games:
            if g.is_visible == True:
                game_ids.add(g.boardgame_id)

    if not game_ids:
        return []

    games = await boardgames_repo.find_all(list(game_ids), 500)

    # Categorize games by player count compatibility
    result = []
    for game in games:
        compatible = True
        if player_count:
            min_p = game.min_players
            max_p = game.max_players
            if min_p and player_count < min_p:
                compatible = False
            if max_p and player_count > max_p:
                compatible = False

        result.append(
            {
                **game.model_dump(),
                "compatible": compatible,
                "is_best": (
                    player_count in (game.best_player_count or [])
                    if player_count
                    else False
                ),
            }
        )

    # Sort: compatible first, then best, then alphabetically
    result.sort(
        key=lambda x: (not x["compatible"], not x["is_best"], x["canonical_name"])
    )

    return result
