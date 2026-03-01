from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from app.services.helper_user_service import get_current_user
from app.services.helper_service import  now_iso

from app.models.boardgame import BoardGameResponse, UserLibraryResponse
from app.dependencies import get_boardgames_repository, get_user_libraries_repository
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository


library_router = APIRouter(prefix="/library", tags=["library"])

# ==================== USER LIBRARY ENDPOINTS ====================

@library_router.get("/", response_model=UserLibraryResponse)
async def get_my_library(
    search: Optional[str] = None,
    min_players: Optional[int] = None,
    max_players: Optional[int] = None,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(get_user_libraries_repository)
):
    library = await user_libraries_repo.get_by_user_id(current_user["id"])
    if not library or not library.get("games"):
        return UserLibraryResponse(games=[], total=0)
    
    game_ids = [g["board_game_id"] for g in library["games"]]
    query = {"id": {"$in": game_ids}}
    
    if search:
        query["canonical_name"] = {"$regex": search, "$options": "i"}
    if min_players:
        query["$or"] = [{"min_players": {"$lte": min_players}}, {"min_players": None}]
    if max_players:
        query["$or"] = [{"max_players": {"$gte": max_players}}, {"max_players": None}]
    
    games = await boardgames_repo.find_all(query, 500)
    return UserLibraryResponse(games=[BoardGameResponse(**g) for g in games], total=len(games))

@library_router.post("/{game_id}")
async def add_to_library(
        game_id: str,
        current_user: dict = Depends(get_current_user),
        boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
        user_libraries_repo: UserLibrariesRepository = Depends(get_user_libraries_repository)):
    #todo: check why here is game_id instead of boardgame_id
    game = await boardgames_repo.get_by_id(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")
    
    library = await user_libraries_repo(current_user["id"])
    if library and any(g["board_game_id"] == game_id for g in library.get("games", [])):
        raise HTTPException(status_code=400, detail="Game already in library")
    
    await user_libraries_repo.add_boardgame(current_user["id"], game_id, True)

    return {"message": "Game added to library"}

@library_router.delete("/{game_id}")
async def remove_from_library(
            game_id: str,
            current_user: dict = Depends(get_current_user),
            user_libraries_repo: UserLibrariesRepository = Depends(get_user_libraries_repository)):
    
    await user_libraries_repo.remove_boardgame(current_user["id"], game_id)
    
    return {"message": "Game removed from library"}

@library_router.patch("/{game_id}/visibility")
async def toggle_visibility(
        game_id: str, 
        visible: bool = Query(...), 
        current_user: dict = Depends(get_current_user),
        user_libraries_repo: UserLibrariesRepository = Depends(get_user_libraries_repository)
        ):
    await user_libraries_repo.set_visibility(current_user["id"], game_id, visible )

    return {"message": "Visibility updated"}