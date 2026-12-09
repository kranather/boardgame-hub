from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user

from app.models.boardgame import (
    BoardGameMetadataResponse,
    BoardGameResponse,
    MetadataSource,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.dependencies import get_boardgames_repository
from app.models.user import UserResponse
from app.repositories.models.boardgame_repo import (
    BoardGameFilter,
    MetadataSourceType,
)


boardgames_router = APIRouter(prefix="/boardgames", tags=["boardgames"])


# ==================== BOARDGAME ENDPOINTS ====================


@boardgames_router.get("/", response_model=List[BoardGameResponse])
async def get_boardgames(
    search: str| None = None,
    min_players: int| None = None,
    max_players: int| None = None,
    min_weight: float| None = None,
    max_weight: float| None = None,
    min_time: int| None = None,
    max_time: int| None = None,
    genres: str| None = None,
    _: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    boardgame_filter = BoardGameFilter(
        canonical_name=search,
        min_players=min_players,
        max_players=max_players,
        min_weight=min_weight,
        max_weight=max_weight,
        min_time=min_time,
        max_time=max_time,
        genres=genres.split(",") if genres else None,
    )

    games = await boardgames_repo.find_all(boardgame_filter, 500)
    return [BoardGameResponse.model_validate(g) for g in games]


@boardgames_router.get("/{game_id}", response_model=BoardGameResponse)
async def get_boardgame(
    game_id: uuid.UUID,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    game = await boardgames_repo.get_by_id(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")
    return BoardGameResponse.model_validate(game)


@boardgames_router.get("/{game_id}/sources", response_model=BoardGameMetadataResponse)
async def get_boardgame_sources(
    game_id: uuid.UUID,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    """Get metadata sources for a game to verify deduplication."""
    game = await boardgames_repo.get_by_id(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")

    sources = game.metadata_sources or []
    game_response = BoardGameMetadataResponse(
        id=str(game_id),
        canonical_name=game.canonical_name,
        bgg_id=game.bgg_id,
        metadata_sources=[
            MetadataSource.model_validate(game_metadata) for game_metadata in sources
        ],
        source_count=len(game.metadata_sources or []),
        has_bgg=any(s.source == MetadataSourceType.BOARDGAMEGEEK  for s in game.metadata_sources or []),
        has_manual=any(s.source == "manual" for s in game.metadata_sources or []),
    )
    return game_response
