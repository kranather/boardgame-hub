from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import List, Optional, Dict, Any, Literal
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
import httpx
import xml.etree.ElementTree as ET

#from app.api import auth
from app.models.auth import TokenResponse, UserLogin
from app.models.user import UserResponse, UserCreate, UserUpdate
from app.models.playgroup import PlayGroupCreate, PlayGroupResponse, PlayGroupUpdate
from app.models.boardgame import BoardGameCreate, BoardGameResponse, UserLibraryResponse
from app.models.gamesession import GameSessionCreate, GameSessionResponse, ParticipantResponse, VoteRequest
from app.models.notification import NotificationResponse
from app.db import db
from app.api.auth_router import auth_router 
from app.api.users_router import users_router
from app.api.playgroups_router import playgroups_router
from app.api.library_router import library_router
from app.api.notifications_router import notifications_router
from app.api.gamesessions_router import gamesessions_router
from app.api.boardgames_router import boardgames_router
from app.services.helper_game_service import find_matching_game, merge_game_metadata


# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'board-game-organizer-secret-key-change-in-production')
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

# BGG API Configuration
BGG_API_TOKEN = os.environ.get('BGG_API_TOKEN', '')


# Create the main app
app = FastAPI(title="Board Game Organizer API")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

#Auth
api_router.include_router(auth_router)
#Users
api_router.include_router(users_router)
#Playgroups
api_router.include_router(playgroups_router)
#boardgames
api_router.include_router(boardgames_router)
#Library
api_router.include_router(library_router)
#Notifications
api_router.include_router(notifications_router)
#GameSessions
api_router.include_router(gamesessions_router)

# Security
security = HTTPBearer(auto_error=False)

# Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ==================== HELPERS ====================

def generate_id() -> str:
    return str(uuid.uuid4())

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())

def create_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS),
        "iat": datetime.now(timezone.utc)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        user = await db.users.find_one({"id": user_id}, {"_id": 0, "password_hash": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def create_notification(user_id: str, notification_type: str, title: str, message: str, data: dict = None):
    notification = {
        "id": generate_id(),
        "user_id": user_id,
        "notification_type": notification_type,
        "title": title,
        "message": message,
        "data": data or {},
        "read": False,
        "created_at": now_iso()
    }
    await db.notifications.insert_one(notification)
    logger.info(f"[MOCK EMAIL] To: {user_id} | Subject: {title} | Body: {message}")
    return notification

# ==================== BGG IMPORT ====================

def get_bgg_headers():
    """Get headers for BGG API requests, including token if configured."""
    headers = {
        "User-Agent": "BoardGameHub/1.0",
        "Accept": "application/xml"
    }
    if BGG_API_TOKEN:
        headers["Authorization"] = f"Bearer {BGG_API_TOKEN}"
    return headers

@api_router.get("/bgg/status")
async def bgg_status():
    """Check BGG API configuration status."""
    return {
        "token_configured": bool(BGG_API_TOKEN),
        "message": "BGG API token is configured" if BGG_API_TOKEN else "BGG API token not configured. Set BGG_API_TOKEN in .env file."
    }

@api_router.get("/bgg/search")
async def search_bgg(query: str):
    import asyncio
    
    if not BGG_API_TOKEN:
        raise HTTPException(
            status_code=503, 
            detail="BGG API token not configured. Please set BGG_API_TOKEN in server configuration."
        )
    
    headers = get_bgg_headers()
    async with httpx.AsyncClient(timeout=30.0) as client:
        for attempt in range(3):
            try:
                response = await client.get(
                    "https://boardgamegeek.com/xmlapi2/search",
                    params={"query": query, "type": "boardgame"},
                    follow_redirects=True,
                    headers=headers
                )
                if response.status_code == 200:
                    break
                if response.status_code == 202:  # BGG queued request
                    await asyncio.sleep(2)
                    continue
                if response.status_code == 401:
                    raise HTTPException(status_code=401, detail="BGG API token is invalid or expired")
                logger.warning(f"BGG returned status {response.status_code}")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"BGG search attempt {attempt + 1} failed: {e}")
            if attempt < 2:
                await asyncio.sleep(1)
        else:
            raise HTTPException(status_code=502, detail="BGG API temporarily unavailable")
        
        root = ET.fromstring(response.content)
        results = []
        for item in root.findall("item")[:20]:
            name_elem = item.find("name")
            year_elem = item.find("yearpublished")
            results.append({
                "bgg_id": item.get("id"),
                "name": name_elem.get("value") if name_elem is not None else "Unknown",
                "year": year_elem.get("value") if year_elem is not None else None
            })
        return results

@api_router.post("/bgg/import/{bgg_id}", response_model=BoardGameResponse)
async def import_from_bgg(bgg_id: str, current_user: dict = Depends(get_current_user)):
    if not BGG_API_TOKEN:
        raise HTTPException(
            status_code=503, 
            detail="BGG API token not configured. Please set BGG_API_TOKEN in server configuration."
        )
    
    # First fetch game data from BGG
    headers = get_bgg_headers()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            "https://boardgamegeek.com/xmlapi2/thing",
            params={"id": bgg_id, "stats": 1},
            follow_redirects=True,
            headers=headers
        )
        if response.status_code == 401:
            raise HTTPException(status_code=401, detail="BGG API token is invalid or expired")
        if response.status_code != 200:
            raise HTTPException(status_code=502, detail="BGG API error")
        
        root = ET.fromstring(response.content)
        item = root.find("item")
        if item is None:
            raise HTTPException(status_code=404, detail="Game not found on BGG")
        
        name = item.find("name[@type='primary']")
        name_value = name.get("value") if name is not None else "Unknown"
        
        # Extract all BGG data
        min_players_elem = item.find("minplayers")
        max_players_elem = item.find("maxplayers")
        playing_time_elem = item.find("playingtime")
        image_elem = item.find("image")
        description_elem = item.find("description")
        year_elem = item.find("yearpublished")
        
        weight = None
        stats = item.find("statistics/ratings/averageweight")
        if stats is not None:
            try:
                weight = float(stats.get("value", 0))
            except:
                pass
        
        # Get categories (boardgamecategory)
        categories = []
        for link in item.findall("link[@type='boardgamecategory']"):
            categories.append(link.get("value"))
        
        # Get mechanics/genres (boardgamemechanic) 
        genres = []
        for link in item.findall("link[@type='boardgamemechanic']"):
            genres.append(link.get("value"))
        
        best_counts = []
        poll = item.find("poll[@name='suggested_numplayers']")
        if poll is not None:
            for results in poll.findall("results"):
                numplayers = results.get("numplayers")
                best_result = results.find("result[@value='Best']")
                if best_result is not None and int(best_result.get("numvotes", 0)) > 0:
                    try:
                        best_counts.append(int(numplayers.replace("+", "")))
                    except:
                        pass
        
        bgg_data = {
            "bgg_id": bgg_id,
            "canonical_name": name_value,
            "min_players": int(min_players_elem.get("value")) if min_players_elem is not None else None,
            "max_players": int(max_players_elem.get("value")) if max_players_elem is not None else None,
            "best_player_count": best_counts,
            "genres": genres[:10],
            "categories": categories[:10],
            "weight": weight,
            "playing_time": int(playing_time_elem.get("value")) if playing_time_elem is not None else None,
            "year_released": int(year_elem.get("value")) if year_elem is not None else None,
            "image_url": image_elem.text if image_elem is not None else None,
            "description": description_elem.text[:500] if description_elem is not None and description_elem.text else None,
        }
    
    # Check for existing game (by BGG ID or name) - DEDUPLICATION
    existing = await find_matching_game(name_value, bgg_id)
    
    if existing:
        # Game exists - merge BGG data (manual data takes priority)
        merge_update = await merge_game_metadata(existing, "boardgamegeek", bgg_data, bgg_id)
        
        if "$set" in merge_update or "$push" in merge_update:
            await db.boardgames.update_one({"id": existing["id"]}, merge_update)
        
        # Add to user's library if not already there
        library = await db.user_libraries.find_one({"user_id": current_user["id"]})
        if not library or not any(g["board_game_id"] == existing["id"] for g in library.get("games", [])):
            await db.user_libraries.update_one(
                {"user_id": current_user["id"]},
                {"$push": {"games": {"board_game_id": existing["id"], "is_visible": True, "added_at": now_iso()}}},
                upsert=True
            )
        
        # Return updated game
        updated_game = await db.boardgames.find_one({"id": existing["id"]}, {"_id": 0})
        return BoardGameResponse(**updated_game)
    
    # No existing game - create new
    game_id = generate_id()
    game = {
        "id": game_id,
        "canonical_name": name_value,
        "min_players": bgg_data["min_players"],
        "max_players": bgg_data["max_players"],
        "best_player_count": bgg_data["best_player_count"],
        "genres": bgg_data["genres"],
        "categories": bgg_data["categories"],
        "weight": bgg_data["weight"],
        "playing_time": bgg_data["playing_time"],
        "year_released": bgg_data["year_released"],
        "image_url": bgg_data["image_url"],
        "description": bgg_data["description"],
        "metadata_sources": [{
            "source": "boardgamegeek",
            "data": {"bgg_id": bgg_id},
            "last_updated": now_iso()
        }],
        "bgg_id": bgg_id,
        "created_at": now_iso()
    }
    
    await db.boardgames.insert_one(game)
    
    # Add to user's library
    await db.user_libraries.update_one(
        {"user_id": current_user["id"]},
        {"$push": {"games": {"board_game_id": game_id, "is_visible": True, "added_at": now_iso()}}},
        upsert=True
    )
    
    return BoardGameResponse(**game)

# ==================== BGG COLLECTION IMPORT ====================

class CollectionImportResponse(BaseModel):
    total_found: int
    imported: int
    skipped: int
    errors: int
    games: List[str]

@api_router.post("/bgg/import-collection", response_model=CollectionImportResponse)
async def import_bgg_collection(current_user: dict = Depends(get_current_user)):
    """Import user's entire BGG collection using their BGG username from settings."""
    import asyncio
    
    if not BGG_API_TOKEN:
        raise HTTPException(
            status_code=503, 
            detail="BGG API token not configured. Please set BGG_API_TOKEN in server configuration."
        )
    
    # Check if user has BGG username set
    bgg_username = current_user.get("bgg_username")
    if not bgg_username:
        raise HTTPException(
            status_code=400, 
            detail="BGG username not set. Please set your BoardGameGeek username in Settings first."
        )
    
    headers = get_bgg_headers()
    
    # Fetch collection from BGG (with retries for 202 queued responses)
    async with httpx.AsyncClient(timeout=60.0) as client:
        collection_xml = None
        for attempt in range(5):
            try:
                response = await client.get(
                    "https://boardgamegeek.com/xmlapi2/collection",
                    params={"username": bgg_username, "own": 1, "stats": 1},
                    follow_redirects=True,
                    headers=headers
                )
                if response.status_code == 200:
                    collection_xml = response.content
                    break
                elif response.status_code == 401:
                    raise HTTPException(status_code=401, detail="BGG API token is invalid or expired")
                elif response.status_code == 202:
                    # BGG queues collection requests, need to retry
                    logger.info(f"BGG collection request queued, attempt {attempt + 1}")
                    await asyncio.sleep(3)
                    continue
                elif response.status_code == 404:
                    raise HTTPException(status_code=404, detail=f"BGG user '{bgg_username}' not found")
                else:
                    logger.warning(f"BGG collection returned status {response.status_code}")
            except httpx.TimeoutException:
                logger.error(f"BGG collection timeout attempt {attempt + 1}")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"BGG collection error: {e}")
            
            if attempt < 4:
                await asyncio.sleep(2)
        
        if not collection_xml:
            raise HTTPException(status_code=502, detail="BGG API temporarily unavailable. Please try again later.")
    
    # Parse collection XML
    try:
        root = ET.fromstring(collection_xml)
    except ET.ParseError as e:
        logger.error(f"Failed to parse BGG collection XML: {e}")
        raise HTTPException(status_code=502, detail="Invalid response from BGG API")
    
    items = root.findall("item")
    if not items:
        return CollectionImportResponse(
            total_found=0,
            imported=0,
            skipped=0,
            errors=0,
            games=[]
        )
    
    imported_games = []
    skipped = 0
    errors = 0
    
    for item in items:
        try:
            bgg_id = item.get("objectid")
            name_elem = item.find("name")
            name = name_elem.text if name_elem is not None else "Unknown"
            
            # Get stats if available
            stats = item.find("stats")
            min_players = None
            max_players = None
            playing_time = None
            
            if stats is not None:
                min_p = stats.get("minplayers")
                max_p = stats.get("maxplayers")
                play_t = stats.get("playingtime")
                min_players = int(min_p) if min_p else None
                max_players = int(max_p) if max_p else None
                playing_time = int(play_t) if play_t else None
            
            # Get image
            image_elem = item.find("image")
            image_url = image_elem.text if image_elem is not None else None
            
            # Get year published
            year_elem = item.find("yearpublished")
            year_released = int(year_elem.text) if year_elem is not None and year_elem.text else None
            
            # Get rating/weight if available
            weight = None
            rating_elem = item.find("stats/rating/averageweight")
            if rating_elem is not None:
                try:
                    weight = float(rating_elem.get("value", 0))
                    if weight == 0:
                        weight = None
                except:
                    pass
            
            # Check for existing game (deduplication)
            existing = await find_matching_game(name, bgg_id)
            
            if existing:
                # Game exists - merge BGG data
                bgg_data = {
                    "bgg_id": bgg_id,
                    "canonical_name": name,
                    "min_players": min_players,
                    "max_players": max_players,
                    "playing_time": playing_time,
                    "image_url": image_url,
                    "weight": weight,
                    "year_released": year_released,
                    "genres": [],
                    "categories": [],
                    "best_player_count": [],
                    "description": None
                }
                merge_update = await merge_game_metadata(existing, "boardgamegeek", bgg_data, bgg_id)
                
                if "$set" in merge_update or "$push" in merge_update:
                    await db.boardgames.update_one({"id": existing["id"]}, merge_update)
                
                # Add to library if not already there
                library = await db.user_libraries.find_one({"user_id": current_user["id"]})
                if not library or not any(g["board_game_id"] == existing["id"] for g in library.get("games", [])):
                    await db.user_libraries.update_one(
                        {"user_id": current_user["id"]},
                        {"$push": {"games": {"board_game_id": existing["id"], "is_visible": True, "added_at": now_iso()}}},
                        upsert=True
                    )
                    imported_games.append(name)
                else:
                    skipped += 1
            else:
                # Create new game
                game_id = generate_id()
                game = {
                    "id": game_id,
                    "canonical_name": name,
                    "min_players": min_players,
                    "max_players": max_players,
                    "best_player_count": [],
                    "genres": [],
                    "categories": [],
                    "weight": weight,
                    "playing_time": playing_time,
                    "year_released": year_released,
                    "image_url": image_url,
                    "description": None,
                    "metadata_sources": [{
                        "source": "boardgamegeek",
                        "data": {"bgg_id": bgg_id},
                        "last_updated": now_iso()
                    }],
                    "bgg_id": bgg_id,
                    "created_at": now_iso()
                }
                await db.boardgames.insert_one(game)
                
                # Add to library
                await db.user_libraries.update_one(
                    {"user_id": current_user["id"]},
                    {"$push": {"games": {"board_game_id": game_id, "is_visible": True, "added_at": now_iso()}}},
                    upsert=True
                )
                imported_games.append(name)
                
        except Exception as e:
            logger.error(f"Error importing game from BGG: {e}")
            errors += 1
            continue
    
    logger.info(f"BGG collection import for {bgg_username}: {len(imported_games)} imported, {skipped} skipped, {errors} errors")
    
    return CollectionImportResponse(
        total_found=len(items),
        imported=len(imported_games),
        skipped=skipped,
        errors=errors,
        games=imported_games[:50]  # Limit response size
    )

# ==================== AVAILABLE GAMES FOR SESSION ====================

@api_router.get("/gamesessions/available-games/{group_id}")
async def get_available_games(
    group_id: str,
    source: Literal["creator", "group"] = "creator",
    player_count: Optional[int] = None,
    current_user: dict = Depends(get_current_user)
):
    group = await db.playgroups.find_one({"id": group_id}, {"_id": 0})
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    if source == "creator":
        user_ids = [current_user["id"]]
    else:
        user_ids = [m["user_id"] for m in group["members"]]
    
    # Get all games from relevant libraries
    libraries = await db.user_libraries.find({"user_id": {"$in": user_ids}}, {"_id": 0}).to_list(100)
    game_ids = set()
    for lib in libraries:
        for g in lib.get("games", []):
            if g.get("is_visible", True):
                game_ids.add(g["board_game_id"])
    
    if not game_ids:
        return []
    
    query = {"id": {"$in": list(game_ids)}}
    games = await db.boardgames.find(query, {"_id": 0}).to_list(500)
    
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
        
        result.append({
            **game,
            "compatible": compatible,
            "is_best": player_count in (game.get("best_player_count") or []) if player_count else False
        })
    
    # Sort: compatible first, then best, then alphabetically
    result.sort(key=lambda x: (not x["compatible"], not x["is_best"], x["canonical_name"]))
    
    return result

# ==================== ROOT ====================

@api_router.get("/")
async def root():
    return {"message": "Board Game Organizer API", "version": "1.0.0"}

@api_router.get("/health")
async def health():
    return {"status": "healthy"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    db.client.close()
