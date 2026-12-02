from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user
from app.helpers.helper_service import generate_uuid, now_iso

from app.models.boardgame import (
    BoardGameCreate,
    BoardGameMetadataResponse,
    BoardGameResponse,
    CheckDuplicateResponse,
    ExistingGameSummary,
    MetadataSource,
)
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
from app.repositories.models.boardgame_repo import (
    BoardGameFilter,
    MetadataSourceDb,
    MetadataSourceType,
    NewBoardGameDb,
)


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
        year_released=data.year_released,
        boardgames_repo=boardgames_repo,
    )

    if existing:
        # Game exists - merge manual data as new source
        merge_update = await merge_game_metadata(
            existing, MetadataSourceType.MANUAL, data.model_dump()
        )

        await boardgames_repo.update(existing.id, merge_update)
        # Add to user's library if not already there
        
        library = await user_libraries_repo.get_by_user_id(current_user.id)
        if not library or not any(g.boardgame_id == existing.id for g in library.games):
            await user_libraries_repo.add_boardgame(current_user.id, existing.id, True)

        # Return updated game
        updated_game = await boardgames_repo.get_by_id(existing.id)
        return BoardGameResponse.model_validate(updated_game)

    # No existing game - create new
    game_id = generate_uuid()
    new_game = NewBoardGameDb(
        id=game_id,
        canonical_name=data.canonical_name,
        min_players=data.min_players,
        max_players=data.max_players,
        player_count=data.player_count,
        genres=data.genres or [],
        categories=data.categories or [],
        weight=data.weight,
        playing_time=data.playing_time,
        year_released=data.year_released,
        image_url=data.image_url,
        description=data.description,
        metadata_sources=[
            MetadataSourceDb(
                source=MetadataSourceType.MANUAL,
                data=data.model_dump(),
                last_updated=now_iso(),
            )
        ],
        bgg_id=None,
        created_at=now_iso(),
    )

    game_id = await boardgames_repo.create(new_game)

    # Add to user's library
    await user_libraries_repo.add_boardgame(current_user.id, game_id, True)
    updated_game = await boardgames_repo.get_by_id(game_id)
    return BoardGameResponse.model_validate(updated_game)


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


# Declared before the /{game_id} routes so that "/check-duplicate/sources"
# is not captured by /{game_id}/sources.
@boardgames_router.get("/check-duplicate/{name}", response_model=CheckDuplicateResponse)
async def check_duplicate(
    name: str,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    """Check if a game name would be considered a duplicate."""
    existing = await find_matching_game(name, boardgames_repo=boardgames_repo)
    if existing:
        return CheckDuplicateResponse(
            is_duplicate=True,
            existing_game=ExistingGameSummary(
                id=str(existing.id),
                canonical_name=existing.canonical_name,
                source_count=len(existing.metadata_sources),
            ),
            normalized_input=normalize_game_name(name),
            normalized_match=normalize_game_name(existing.canonical_name),
        )
    return CheckDuplicateResponse(
        is_duplicate=False,
        normalized_input=normalize_game_name(name),
    )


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
