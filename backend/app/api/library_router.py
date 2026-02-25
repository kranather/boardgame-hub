from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from app.services.helper_user_service import get_current_user
from app.services.helper_service import  now_iso

from app.db import db
from app.models.boardgame import BoardGameResponse, UserLibraryResponse


library_router = APIRouter(prefix="/library", tags=["library"])

# ==================== USER LIBRARY ENDPOINTS ====================

@library_router.get("/", response_model=UserLibraryResponse)
async def get_my_library(
    search: Optional[str] = None,
    min_players: Optional[int] = None,
    max_players: Optional[int] = None,
    current_user: dict = Depends(get_current_user)
):
    library = await db.user_libraries.find_one({"user_id": current_user["id"]}, {"_id": 0})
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
    
    games = await db.boardgames.find(query, {"_id": 0}).to_list(500)
    return UserLibraryResponse(games=[BoardGameResponse(**g) for g in games], total=len(games))

@library_router.post("/{game_id}")
async def add_to_library(game_id: str, current_user: dict = Depends(get_current_user)):
    game = await db.boardgames.find_one({"id": game_id})
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")
    
    library = await db.user_libraries.find_one({"user_id": current_user["id"]})
    if library and any(g["board_game_id"] == game_id for g in library.get("games", [])):
        raise HTTPException(status_code=400, detail="Game already in library")
    
    await db.user_libraries.update_one(
        {"user_id": current_user["id"]},
        {"$push": {"games": {"board_game_id": game_id, "is_visible": True, "added_at": now_iso()}}},
        upsert=True
    )
    return {"message": "Game added to library"}

@library_router.delete("/{game_id}")
async def remove_from_library(game_id: str, current_user: dict = Depends(get_current_user)):
    await db.user_libraries.update_one(
        {"user_id": current_user["id"]},
        {"$pull": {"games": {"board_game_id": game_id}}}
    )
    return {"message": "Game removed from library"}

@library_router.patch("/{game_id}/visibility")
async def toggle_visibility(game_id: str, visible: bool = Query(...), current_user: dict = Depends(get_current_user)):
    await db.user_libraries.update_one(
        {"user_id": current_user["id"], "games.board_game_id": game_id},
        {"$set": {"games.$.is_visible": visible}}
    )
    return {"message": "Visibility updated"}