from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user

from app.models.gamesession import (
    GameSessionCreateRequest,
    GameSessionResponse,
    ParticipantResponse,
    VoteRequest,
)
from app.helpers.helper_service import generate_id, now_iso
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

gamesessions_router = APIRouter(prefix="/gamesessions", tags=["gamesessions"])

# Helper


async def check_and_close_session(
    session_id: str, gamesessions_repo: GameSessionsRepository
):
    """Check if session should be closed and finalize if so."""
    session = await gamesessions_repo.get_by_id(session_id)
    if not session or session["status"] != "voting":
        return

    accepted_users = [
        p["user_id"] for p in session["participants"] if p["status"] == "accepted"
    ]
    if not accepted_users:
        return

    # Check if all accepted users have voted on all polls
    all_voted = True

    if session.get("date_poll"):
        voted_users = {v["user_id"] for v in session["date_poll"]["votes"]}
        if not all(u in voted_users for u in accepted_users):
            all_voted = False

    if session.get("game_poll"):
        voted_users = {v["user_id"] for v in session["game_poll"]["votes"]}
        if not all(u in voted_users for u in accepted_users):
            all_voted = False

    if all_voted:
        # Determine winners and close
        final_date = session.get("fixed_date")
        final_game = session.get("fixed_board_game_id")

        if session.get("date_poll"):
            # Count votes and pick winner
            vote_counts = {}
            for v in session["date_poll"]["votes"]:
                vote_counts[v["option_id"]] = vote_counts.get(v["option_id"], 0) + 1
            if vote_counts:
                winner_id = max(vote_counts, key=vote_counts.get)
                winner_opt = next(
                    (
                        o
                        for o in session["date_poll"]["options"]
                        if o["id"] == winner_id
                    ),
                    None,
                )
                if winner_opt:
                    final_date = winner_opt["date"]

        if session.get("game_poll"):
            vote_counts = {}
            for v in session["game_poll"]["votes"]:
                vote_counts[v["option_id"]] = vote_counts.get(v["option_id"], 0) + 1
            if vote_counts:
                winner_id = max(vote_counts, key=vote_counts.get)
                winner_opt = next(
                    (
                        o
                        for o in session["game_poll"]["options"]
                        if o["id"] == winner_id
                    ),
                    None,
                )
                if winner_opt:
                    final_game = winner_opt["board_game_id"]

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
    group = await playgroups_repo.get_by_id(data.play_group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(m["user_id"] == current_user["id"] for m in group["members"]):
        raise HTTPException(status_code=403, detail="Not a member of this group")

    session_id = generate_id()

    # Initialize participants from group members
    participants = [
        {
            "user_id": m["user_id"],
            "status": "accepted" if m["user_id"] == current_user["id"] else "pending",
            "responded_at": now_iso() if m["user_id"] == current_user["id"] else None,
        }
        for m in group["members"]
    ]

    # Build date poll if needed
    date_poll = None
    if data.date_selection_type == "poll" and data.date_options:
        date_poll = {
            "id": generate_id(),
            "poll_type": "date",
            "options": [
                {"id": generate_id(), "date": opt.date, "time": opt.time}
                for opt in data.date_options
            ],
            "votes": [],
        }

    # Build game poll if needed
    game_poll = None
    if data.game_selection_type == "poll" and data.game_options:
        game_poll = {
            "id": generate_id(),
            "poll_type": "boardgame",
            "options": [
                {"id": generate_id(), "board_game_id": gid} for gid in data.game_options
            ],
            "votes": [],
        }

    session = {
        "id": session_id,
        "play_group_id": data.play_group_id,
        "created_by": current_user["id"],
        "status": "voting" if (date_poll or game_poll) else "proposed",
        "deadline": data.deadline,
        "participants": participants,
        "date_selection_type": data.date_selection_type,
        "fixed_date": data.fixed_date,
        "date_poll": date_poll,
        "game_selection_type": data.game_selection_type,
        "fixed_board_game_id": data.fixed_board_game_id,
        "game_poll": game_poll,
        "final_date": data.fixed_date if data.date_selection_type == "fixed" else None,
        "final_board_game_id": (
            data.fixed_board_game_id if data.game_selection_type == "fixed" else None
        ),
        "created_at": now_iso(),
    }

    await gamesessions_repo.create(session)

    # Send notifications to participants
    for p in participants:
        if p["user_id"] != current_user["id"]:
            await notifications_repo.create_new_notification(
                p["user_id"],
                "session_invite",
                "New Game Session",
                f"You've been invited to a game session in {group['name']}",
                {"session_id": session_id, "group_id": data.play_group_id},
            )

    return GameSessionResponse(**session)


@gamesessions_router.get("/", response_model=List[GameSessionResponse])
async def get_gamesessions(
    group_id: Optional[str] = None,
    status: Optional[str] = None,
    include_closed: bool = False,
    current_user: UserResponse = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    current_user_id = str(current_user.id)
    query = {"participants.user_id": current_user_id}
    if group_id:
        query["play_group_id"] = group_id
    if status:
        query["status"] = status
    elif not include_closed:
        query["status"] = {"$nin": ["closed", "cancelled"]}

    sessions = await gamesessions_repo.find_all(query, 100)

    return [GameSessionResponse(**s) for s in sessions]


@gamesessions_router.get("/{session_id}", response_model=GameSessionResponse)
async def get_gamesession(
    session_id: str,
    current_user: dict = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if not any(p["user_id"] == current_user["id"] for p in session["participants"]):
        raise HTTPException(status_code=403, detail="Not a participant of this session")
    return GameSessionResponse(**session)


@gamesessions_router.post("/{session_id}/respond")
async def respond_to_session(
    session_id: str,
    response: ParticipantResponse,
    current_user: dict = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")

    participant = next(
        (p for p in session["participants"] if p["user_id"] == current_user["id"]), None
    )
    if not participant:
        raise HTTPException(status_code=403, detail="Not a participant of this session")

    await gamesessions_repo.update_session_status_response(
        session_id, current_user["id"], response.status
    )

    # Check if all have responded
    updated = await gamesessions_repo.get_by_id(session_id)
    all_responded = all(p["status"] != "pending" for p in updated["participants"])

    if all_responded and updated["status"] == "voting":
        # Auto-close if no polls or all votes in
        await check_and_close_session(session_id, gamesessions_repo)

    return {"message": "Response recorded"}


@gamesessions_router.post("/{session_id}/vote/date")
async def vote_date(
    session_id: str,
    vote: VoteRequest,
    current_user: dict = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session["status"] != "voting":
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.get("date_poll"):
        raise HTTPException(status_code=400, detail="No date poll for this session")

    # Remove existing vote
    await gamesessions_repo.remove_session_vote(session_id, current_user["id"])

    # Add new vote
    await gamesessions_repo.add_session_vote(
        session_id, current_user["id"], vote.option_id
    )

    await check_and_close_session(session_id, gamesessions_repo)
    return {"message": "Vote recorded"}


@gamesessions_router.post("/{session_id}/vote/game")
async def vote_game(
    session_id: str,
    vote: VoteRequest,
    current_user: dict = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session["status"] != "voting":
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.get("game_poll"):
        raise HTTPException(status_code=400, detail="No game poll for this session")

    # Remove existing vote
    await gamesessions_repo.remove_session_vote(session_id, current_user["id"])

    # Add new vote
    await gamesessions_repo.add_session_vote(
        session_id, current_user["id"], vote.option_id
    )

    await check_and_close_session(session_id, gamesessions_repo)
    return {"message": "Vote recorded"}


@gamesessions_router.patch("/{session_id}/cancel")
async def cancel_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    session = await gamesessions_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session["created_by"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Only creator can cancel session")

    await gamesessions_repo.cancel_session(session_id)

    # Notify participants
    for p in session["participants"]:
        if p["user_id"] != current_user["id"]:
            await notifications_repo.create_new_notification(
                p["user_id"],
                "session_cancelled",
                "Game Session Cancelled",
                "A game session you were part of has been cancelled",
                {"session_id": session_id},
            )

    return {"message": "Session cancelled"}


# ==================== AVAILABLE GAMES FOR SESSION ====================
@gamesessions_router.get("/available-games/{group_id}")
async def get_available_games(
    group_id: str,
    source: Literal["creator", "group"] = "creator",
    player_count: Optional[int] = None,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    group = await playgroups_repo.get_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    if source == "creator":
        user_ids = [current_user["id"]]
    else:
        user_ids = [m["user_id"] for m in group["members"]]

    # Get all games from relevant libraries
    libraries = await user_libraries_repo.get_by_user_ids(user_ids, 100)

    game_ids = set()
    for lib in libraries:
        for g in lib.get("games", []):
            if g.get("is_visible", True):
                game_ids.add(g["board_game_id"])

    if not game_ids:
        return []

    query = {"id": {"$in": list(game_ids)}}
    games = await boardgames_repo.find_all(query, 500)

    # Categorize games by player count compatibility
    result = []
    for game in games:
        compatible = True
        if player_count:
            min_p = game.get("min_players")
            max_p = game.get("max_players")
            if min_p and player_count < min_p:
                compatible = False
            if max_p and player_count > max_p:
                compatible = False

        result.append(
            {
                **game,
                "compatible": compatible,
                "is_best": (
                    player_count in (game.get("best_player_count") or [])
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
