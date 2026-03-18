from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from app.helpers.helper_user_service import get_current_user

from app.models.boardgame import BoardGameResponse, UserLibraryResponse
from app.dependencies import get_boardgames_repository, get_user_libraries_repository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.models.user import UserResponse
from app.repositories.models.boardgame_repo import BoardGameFilter


library_router = APIRouter(prefix="/library", tags=["library"])

# ==================== USER LIBRARY ENDPOINTS ====================


@library_router.get("/", response_model=UserLibraryResponse)
async def get_my_library(
    search: Optional[str] = None,
    min_players: Optional[int] = None,
    max_players: Optional[int] = None,
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    current_user_id = uuid.UUID(current_user.id)
    library = await user_libraries_repo.get_by_user_id(current_user_id)
    if not library or not library.games:
        return UserLibraryResponse(games=[], total=0)

    game_ids = [g.boardgame_id for g in library.games]
    
    boardgame_filter = BoardGameFilter(
        game_ids=game_ids
    )
    
    if search:
        boardgame_filter.canonical_name = search 
    if min_players:
        boardgame_filter.min_players = min_players
    if max_players:
        boardgame_filter.max_players = max_players

    games = await boardgames_repo.find_all(boardgame_filter, 500)
    return UserLibraryResponse(
        games=[BoardGameResponse.model_validate(g) for g in games], total=len(games)
    )


@library_router.post("/{game_id}")
async def add_to_library(
    game_id: str,
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    boardgame_id = uuid.UUID(game_id)
    current_user_id = uuid.UUID(current_user.id)
    
    game = await boardgames_repo.get_by_id(boardgame_id)
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")

    library = await user_libraries_repo.get_by_user_id(current_user_id)
    if library and any(g.boardgame_id == boardgame_id for g in library.games or []):
        raise HTTPException(status_code=400, detail="Game already in library")

    await user_libraries_repo.add_boardgame(current_user_id, boardgame_id, True)

    return {"message": "Game added to library"}


@library_router.delete("/{game_id}")
async def remove_from_library(
    game_id: str,
    current_user: UserResponse = Depends(get_current_user),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    boardgame_id = uuid.UUID(game_id)
    current_user_id = uuid.UUID(current_user.id)
    
    await user_libraries_repo.remove_boardgame(current_user_id, boardgame_id)

    return {"message": "Game removed from library"}


@library_router.patch("/{game_id}/visibility")
async def toggle_visibility(
    game_id: str,
    visible: bool = Query(...),
    current_user: UserResponse = Depends(get_current_user),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    boardgame_id = uuid.UUID(game_id)
    current_user_id = uuid.UUID(game_id)
    await user_libraries_repo.set_visibility(current_user_id, boardgame_id, visible)

    return {"message": "Visibility updated"}
