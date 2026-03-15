from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user
from app.helpers.helper_service import generate_id, now_iso

from app.models.boardgame import BoardGameCreate, BoardGameResponse
from app.helpers.helper_game_service import (
    find_matching_game,
    merge_game_metadata,
    normalize_game_name,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.dependencies import get_boardgames_repository, get_user_libraries_repository
from app.models.user import UserResponse


boardgames_router = APIRouter(prefix="/boardgames", tags=["boardgames"])


# ==================== BOARDGAME ENDPOINTS ====================


@boardgames_router.post("/", response_model=BoardGameResponse)
async def create_boardgame(
    data: BoardGameCreate,
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    # Check for existing game with similar name (deduplication)
    existing = await find_matching_game(
        data.canonical_name, 
        boardgames_repo=boardgames_repo
    )

    if existing:
        # Game exists - merge manual data as new source
        merge_update = await merge_game_metadata(existing, "manual", data.model_dump())

        # For manual source, we update fields if they have values
        manual_fields = {}
        for field in [
            "min_players",
            "max_players",
            "playing_time",
            "weight",
            "description",
        ]:
            if getattr(data, field) is not None:
                manual_fields[field] = getattr(data, field)
        if data.genres:
            existing_genres = set(existing.get("genres", []))
            manual_fields["genres"] = list(existing_genres | set(data.genres))
        if data.best_player_count:
            existing_best = set(existing.get("best_player_count", []))
            manual_fields["best_player_count"] = list(
                existing_best | set(data.best_player_count)
            )

        if manual_fields:
            if "$set" not in merge_update:
                merge_update["$set"] = {}
            merge_update["$set"].update(manual_fields)

        # Apply update
        if "$set" in merge_update or "$push" in merge_update:
            await boardgames_repo.update(existing["id"], merge_update)

        # Add to user's library if not already there
        current_user_id = uuid.UUID(current_user.id)
        library = await user_libraries_repo.get_by_user_id(current_user_id)
        if not library or not any(
            g["board_game_id"] == existing["id"] for g in library.games
        ):
            await user_libraries_repo.add_boardgame(
                current_user["id"], existing["id"], True
            )

        # Return updated game
        updated_game = await boardgames_repo.get_by_id(existing["id"])
        return BoardGameResponse(**updated_game)

    # No existing game - create new
    game_id = generate_id()
    game = {
        "id": game_id,
        "canonical_name": data.canonical_name,
        "min_players": data.min_players,
        "max_players": data.max_players,
        "best_player_count": data.best_player_count or [],
        "genres": data.genres or [],
        "categories": data.categories or [],
        "weight": data.weight,
        "playing_time": data.playing_time,
        "year_released": data.year_released,
        "image_url": data.image_url,
        "description": data.description,
        "metadata_sources": [
            {"source": "manual", "data": data.model_dump(), "last_updated": now_iso()}
        ],
        "bgg_id": None,
        "created_at": now_iso(),
    }
    await boardgames_repo.create(game)

    # Add to user's library
    await user_libraries_repo.add_boardgame(current_user["id"], game_id, True)

    return BoardGameResponse(**game)


@boardgames_router.get("/", response_model=List[BoardGameResponse])
async def get_boardgames(
    search: Optional[str] = None,
    min_players: Optional[int] = None,
    max_players: Optional[int] = None,
    min_weight: Optional[float] = None,
    max_weight: Optional[float] = None,
    min_time: Optional[int] = None,
    max_time: Optional[int] = None,
    genres: Optional[str] = None,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    query = {}
    if search:
        query["canonical_name"] = {"$regex": search, "$options": "i"}
    if min_players:
        query["min_players"] = {"$lte": min_players}
    if max_players:
        query["max_players"] = {"$gte": max_players}
    if min_weight:
        query["weight"] = {"$gte": min_weight}
    if max_weight:
        query.setdefault("weight", {})["$lte"] = max_weight
    if min_time:
        query["playing_time"] = {"$gte": min_time}
    if max_time:
        query.setdefault("playing_time", {})["$lte"] = max_time
    if genres:
        genre_list = genres.split(",")
        query["genres"] = {"$in": genre_list}

    games = await boardgames_repo.find_all(query, 500)
    return [BoardGameResponse(**g) for g in games]


@boardgames_router.get("/{game_id}", response_model=BoardGameResponse)
async def get_boardgame(
    game_id: str,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    game = await boardgames_repo.get_by_id(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")
    return BoardGameResponse(**game)


@boardgames_router.get("/{game_id}/sources")
async def get_boardgame_sources(
    game_id: str,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    """Get metadata sources for a game to verify deduplication."""
    game = await boardgames_repo.get_by_id(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")

    return {
        "id": game["id"],
        "canonical_name": game["canonical_name"],
        "bgg_id": game.get("bgg_id"),
        "metadata_sources": game.get("metadata_sources", []),
        "source_count": len(game.get("metadata_sources", [])),
        "has_manual": any(
            s["source"] == "manual" for s in game.get("metadata_sources", [])
        ),
        "has_bgg": any(
            s["source"] == "boardgamegeek" for s in game.get("metadata_sources", [])
        ),
    }


@boardgames_router.get("/check-duplicate/{name}")
async def check_duplicate(
    name: str,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    """Check if a game name would be considered a duplicate."""
    existing = await find_matching_game(name, boardgames_repo=boardgames_repo)
    if existing:
        return {
            "is_duplicate": True,
            "existing_game": {
                "id": existing["id"],
                "canonical_name": existing["canonical_name"],
                "source_count": len(existing.get("metadata_sources", [])),
            },
            "normalized_input": normalize_game_name(name),
            "normalized_match": normalize_game_name(existing["canonical_name"]),
        }
    return {"is_duplicate": False, "normalized_input": normalize_game_name(name)}
