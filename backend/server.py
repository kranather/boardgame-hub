from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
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

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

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

# Security
security = HTTPBearer(auto_error=False)

# Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ==================== MODELS ====================

# User Models
class OAuthAccount(BaseModel):
    provider: Literal["google", "facebook"]
    provider_id: str
    email: str

class NotificationSettings(BaseModel):
    email_enabled: bool = False
    in_app_enabled: bool = True

class UserBase(BaseModel):
    email: EmailStr
    nickname: str
    display_name: str
    avatar_url: Optional[str] = None
    theme_preference: Literal["dark", "light"] = "dark"
    notification_settings: NotificationSettings = Field(default_factory=NotificationSettings)
    bgg_username: Optional[str] = None
    oauth_accounts: List[OAuthAccount] = []

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    nickname: str
    display_name: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    email: str
    nickname: str
    display_name: str
    avatar_url: Optional[str] = None
    theme_preference: str = "dark"
    notification_settings: NotificationSettings
    bgg_username: Optional[str] = None
    created_at: str

class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    theme_preference: Optional[Literal["dark", "light"]] = None
    notification_settings: Optional[NotificationSettings] = None
    bgg_username: Optional[str] = None

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

# PlayGroup Models
class PlayGroupMember(BaseModel):
    user_id: str
    role: Literal["admin", "member"]
    joined_at: str

class PlayGroupInvitation(BaseModel):
    id: str
    code: str
    created_by: str
    created_at: str
    used: bool = False
    used_by: Optional[str] = None

class PlayGroupCreate(BaseModel):
    name: str

class PlayGroupResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    members: List[PlayGroupMember]
    invitations: List[PlayGroupInvitation] = []
    created_at: str
    created_by: str

class PlayGroupUpdate(BaseModel):
    name: Optional[str] = None

# BoardGame Models
class MetadataSource(BaseModel):
    source: Literal["manual", "boardgamegeek", "other"]
    data: Dict[str, Any]
    last_updated: str

class BoardGameCreate(BaseModel):
    canonical_name: str
    min_players: Optional[int] = None
    max_players: Optional[int] = None
    best_player_count: Optional[List[int]] = None
    genres: Optional[List[str]] = []
    categories: Optional[List[str]] = []
    weight: Optional[float] = None
    playing_time: Optional[int] = None
    year_released: Optional[int] = None
    image_url: Optional[str] = None
    description: Optional[str] = None

class BoardGameResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    canonical_name: str
    min_players: Optional[int] = None
    max_players: Optional[int] = None
    best_player_count: Optional[List[int]] = []
    genres: List[str] = []
    categories: List[str] = []
    weight: Optional[float] = None
    playing_time: Optional[int] = None
    year_released: Optional[int] = None
    image_url: Optional[str] = None
    description: Optional[str] = None
    metadata_sources: List[MetadataSource] = []
    bgg_id: Optional[str] = None
    created_at: str

class UserBoardGameEntry(BaseModel):
    board_game_id: str
    is_visible: bool = True
    added_at: str

class UserLibraryResponse(BaseModel):
    games: List[BoardGameResponse]
    total: int

# GameSession Models
class DateOption(BaseModel):
    date: str
    time: Optional[str] = None

class PollVote(BaseModel):
    user_id: str
    option_id: str
    voted_at: str

class Poll(BaseModel):
    id: str
    poll_type: Literal["date", "boardgame"]
    options: List[Dict[str, Any]]
    votes: List[PollVote] = []

class SessionParticipant(BaseModel):
    user_id: str
    status: Literal["pending", "accepted", "declined"]
    responded_at: Optional[str] = None

class GameSessionCreate(BaseModel):
    play_group_id: str
    date_selection_type: Literal["fixed", "poll"]
    fixed_date: Optional[str] = None
    date_options: Optional[List[DateOption]] = None
    game_selection_type: Literal["fixed", "poll"]
    fixed_board_game_id: Optional[str] = None
    game_options: Optional[List[str]] = None  # List of board game IDs
    deadline: Optional[str] = None
    game_source: Literal["creator", "group"] = "creator"

class GameSessionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    play_group_id: str
    created_by: str
    status: Literal["proposed", "voting", "closed", "cancelled"]
    deadline: Optional[str] = None
    participants: List[SessionParticipant]
    date_selection_type: str
    fixed_date: Optional[str] = None
    date_poll: Optional[Poll] = None
    game_selection_type: str
    fixed_board_game_id: Optional[str] = None
    game_poll: Optional[Poll] = None
    final_date: Optional[str] = None
    final_board_game_id: Optional[str] = None
    created_at: str

class GameSessionUpdate(BaseModel):
    status: Optional[Literal["proposed", "voting", "closed", "cancelled"]] = None

class VoteRequest(BaseModel):
    option_id: str

class ParticipantResponse(BaseModel):
    status: Literal["accepted", "declined"]

# Notification Models
class NotificationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    user_id: str
    notification_type: str
    title: str
    message: str
    data: Dict[str, Any] = {}
    read: bool = False
    created_at: str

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

# ==================== AUTH ENDPOINTS ====================

@api_router.post("/auth/register", response_model=TokenResponse)
async def register(user_data: UserCreate):
    # Check if email already exists
    existing = await db.users.find_one({"email": user_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Check if nickname already exists
    existing_nickname = await db.users.find_one({"nickname": user_data.nickname})
    if existing_nickname:
        raise HTTPException(status_code=400, detail="Nickname already taken")
    
    user_id = generate_id()
    user = {
        "id": user_id,
        "email": user_data.email,
        "password_hash": hash_password(user_data.password),
        "nickname": user_data.nickname,
        "display_name": user_data.display_name or user_data.nickname,
        "avatar_url": None,
        "theme_preference": "dark",
        "notification_settings": {"email_enabled": False, "in_app_enabled": True},
        "bgg_username": None,
        "oauth_accounts": [],
        "created_at": now_iso()
    }
    await db.users.insert_one(user)
    
    # Create user library
    await db.user_libraries.insert_one({"user_id": user_id, "games": []})
    
    token = create_token(user_id, user_data.email)
    user_response = {k: v for k, v in user.items() if k != "password_hash"}
    return TokenResponse(access_token=token, user=UserResponse(**user_response))

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user or not verify_password(credentials.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_token(user["id"], user["email"])
    user_response = {k: v for k, v in user.items() if k != "password_hash"}
    return TokenResponse(access_token=token, user=UserResponse(**user_response))

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(**current_user)

# ==================== USER ENDPOINTS ====================

@api_router.patch("/users/me", response_model=UserResponse)
async def update_user(update_data: UserUpdate, current_user: dict = Depends(get_current_user)):
    update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}
    if update_dict.get("notification_settings"):
        update_dict["notification_settings"] = update_data.notification_settings.model_dump()
    
    if update_dict:
        await db.users.update_one({"id": current_user["id"]}, {"$set": update_dict})
    
    updated_user = await db.users.find_one({"id": current_user["id"]}, {"_id": 0, "password_hash": 0})
    return UserResponse(**updated_user)

@api_router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: str, current_user: dict = Depends(get_current_user)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0, "password_hash": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(**user)

# ==================== PLAYGROUP ENDPOINTS ====================

@api_router.post("/playgroups", response_model=PlayGroupResponse)
async def create_playgroup(data: PlayGroupCreate, current_user: dict = Depends(get_current_user)):
    group_id = generate_id()
    group = {
        "id": group_id,
        "name": data.name,
        "members": [{
            "user_id": current_user["id"],
            "role": "admin",
            "joined_at": now_iso()
        }],
        "invitations": [],
        "created_at": now_iso(),
        "created_by": current_user["id"]
    }
    await db.playgroups.insert_one(group)
    return PlayGroupResponse(**group)

@api_router.get("/playgroups", response_model=List[PlayGroupResponse])
async def get_playgroups(current_user: dict = Depends(get_current_user)):
    groups = await db.playgroups.find(
        {"members.user_id": current_user["id"]},
        {"_id": 0}
    ).to_list(100)
    return [PlayGroupResponse(**g) for g in groups]

@api_router.get("/playgroups/{group_id}", response_model=PlayGroupResponse)
async def get_playgroup(group_id: str, current_user: dict = Depends(get_current_user)):
    group = await db.playgroups.find_one({"id": group_id}, {"_id": 0})
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(m["user_id"] == current_user["id"] for m in group["members"]):
        raise HTTPException(status_code=403, detail="Not a member of this group")
    return PlayGroupResponse(**group)

@api_router.patch("/playgroups/{group_id}", response_model=PlayGroupResponse)
async def update_playgroup(group_id: str, data: PlayGroupUpdate, current_user: dict = Depends(get_current_user)):
    group = await db.playgroups.find_one({"id": group_id}, {"_id": 0})
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    member = next((m for m in group["members"] if m["user_id"] == current_user["id"]), None)
    if not member or member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can update the group")
    
    update_dict = {k: v for k, v in data.model_dump().items() if v is not None}
    if update_dict:
        await db.playgroups.update_one({"id": group_id}, {"$set": update_dict})
    
    updated = await db.playgroups.find_one({"id": group_id}, {"_id": 0})
    return PlayGroupResponse(**updated)

@api_router.post("/playgroups/{group_id}/invitations")
async def create_invitation(group_id: str, current_user: dict = Depends(get_current_user)):
    group = await db.playgroups.find_one({"id": group_id}, {"_id": 0})
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    member = next((m for m in group["members"] if m["user_id"] == current_user["id"]), None)
    if not member or member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can create invitations")
    
    invitation = {
        "id": generate_id(),
        "code": str(uuid.uuid4())[:8].upper(),
        "created_by": current_user["id"],
        "created_at": now_iso(),
        "used": False,
        "used_by": None
    }
    await db.playgroups.update_one({"id": group_id}, {"$push": {"invitations": invitation}})
    return invitation

@api_router.post("/playgroups/join/{invite_code}")
async def join_playgroup(invite_code: str, current_user: dict = Depends(get_current_user)):
    group = await db.playgroups.find_one(
        {"invitations.code": invite_code, "invitations.used": False},
        {"_id": 0}
    )
    if not group:
        raise HTTPException(status_code=404, detail="Invalid or expired invitation")
    
    if any(m["user_id"] == current_user["id"] for m in group["members"]):
        raise HTTPException(status_code=400, detail="Already a member of this group")
    
    new_member = {
        "user_id": current_user["id"],
        "role": "member",
        "joined_at": now_iso()
    }
    
    await db.playgroups.update_one(
        {"id": group["id"], "invitations.code": invite_code},
        {
            "$push": {"members": new_member},
            "$set": {"invitations.$.used": True, "invitations.$.used_by": current_user["id"]}
        }
    )
    
    updated = await db.playgroups.find_one({"id": group["id"]}, {"_id": 0})
    return PlayGroupResponse(**updated)

@api_router.delete("/playgroups/{group_id}/members/{user_id}")
async def remove_member(group_id: str, user_id: str, current_user: dict = Depends(get_current_user)):
    group = await db.playgroups.find_one({"id": group_id}, {"_id": 0})
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    current_member = next((m for m in group["members"] if m["user_id"] == current_user["id"]), None)
    if not current_member or current_member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can remove members")
    
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot remove yourself")
    
    await db.playgroups.update_one(
        {"id": group_id},
        {"$pull": {"members": {"user_id": user_id}}}
    )
    return {"message": "Member removed"}

@api_router.patch("/playgroups/{group_id}/members/{user_id}/promote")
async def promote_member(group_id: str, user_id: str, current_user: dict = Depends(get_current_user)):
    group = await db.playgroups.find_one({"id": group_id}, {"_id": 0})
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    current_member = next((m for m in group["members"] if m["user_id"] == current_user["id"]), None)
    if not current_member or current_member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can promote members")
    
    await db.playgroups.update_one(
        {"id": group_id, "members.user_id": user_id},
        {"$set": {"members.$.role": "admin"}}
    )
    return {"message": "Member promoted to admin"}

# ==================== DEDUPLICATION HELPERS ====================

import re
import unicodedata

def normalize_game_name(name: str) -> str:
    """Normalize game name for deduplication matching."""
    # Convert to lowercase
    normalized = name.lower()
    # Remove accents
    normalized = unicodedata.normalize('NFKD', normalized).encode('ASCII', 'ignore').decode('ASCII')
    # Remove special characters, keep only alphanumeric and spaces
    normalized = re.sub(r'[^a-z0-9\s]', '', normalized)
    # Remove common suffixes/editions
    normalized = re.sub(r'\b(edition|ed|deluxe|anniversary|collector|revised|second|third|2nd|3rd)\b', '', normalized)
    # Collapse multiple spaces
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    return normalized

async def find_matching_game(name: str, bgg_id: str = None):
    """Find existing game by BGG ID or normalized name."""
    # First try exact BGG ID match
    if bgg_id:
        existing = await db.boardgames.find_one({"bgg_id": bgg_id}, {"_id": 0})
        if existing:
            return existing
    
    # Try normalized name match
    normalized_name = normalize_game_name(name)
    all_games = await db.boardgames.find({}, {"_id": 0}).to_list(1000)
    
    for game in all_games:
        if normalize_game_name(game["canonical_name"]) == normalized_name:
            return game
    
    return None

async def merge_game_metadata(existing_game: dict, new_source: str, new_data: dict, bgg_id: str = None) -> dict:
    """Merge new metadata into existing game, preserving manual data priority."""
    update = {"$set": {}}
    
    # Add new metadata source
    new_metadata = {
        "source": new_source,
        "data": new_data,
        "last_updated": now_iso()
    }
    
    # Check if source already exists
    existing_sources = existing_game.get("metadata_sources", [])
    source_exists = any(s["source"] == new_source for s in existing_sources)
    
    if source_exists:
        # Update existing source
        for i, source in enumerate(existing_sources):
            if source["source"] == new_source:
                existing_sources[i] = new_metadata
                break
        update["$set"]["metadata_sources"] = existing_sources
    else:
        # Add new source
        update["$push"] = {"metadata_sources": new_metadata}
    
    # Update BGG ID if provided and not already set
    if bgg_id and not existing_game.get("bgg_id"):
        update["$set"]["bgg_id"] = bgg_id
    
    # For fields from BGG, only update if current value is None (manual data takes priority)
    if new_source == "boardgamegeek":
        for field in ["min_players", "max_players", "playing_time", "weight", "image_url", "description", "year_released"]:
            if existing_game.get(field) is None and new_data.get(field) is not None:
                update["$set"][field] = new_data[field]
        
        # Merge genres (union of existing and new)
        existing_genres = set(existing_game.get("genres", []))
        new_genres = set(new_data.get("genres", []))
        merged_genres = list(existing_genres | new_genres)
        if merged_genres != list(existing_genres):
            update["$set"]["genres"] = merged_genres
        
        # Merge categories (union of existing and new)
        existing_categories = set(existing_game.get("categories", []))
        new_categories = set(new_data.get("categories", []))
        merged_categories = list(existing_categories | new_categories)
        if merged_categories != list(existing_categories):
            update["$set"]["categories"] = merged_categories
        
        # Merge best player counts
        existing_best = set(existing_game.get("best_player_count", []))
        new_best = set(new_data.get("best_player_count", []))
        merged_best = list(existing_best | new_best)
        if merged_best != list(existing_best):
            update["$set"]["best_player_count"] = merged_best
    
    # Clean up empty $set
    if not update["$set"]:
        del update["$set"]
    
    return update

# ==================== BOARDGAME ENDPOINTS ====================

@api_router.post("/boardgames", response_model=BoardGameResponse)
async def create_boardgame(data: BoardGameCreate, current_user: dict = Depends(get_current_user)):
    # Check for existing game with similar name (deduplication)
    existing = await find_matching_game(data.canonical_name)
    
    if existing:
        # Game exists - merge manual data as new source
        merge_update = await merge_game_metadata(
            existing, 
            "manual", 
            data.model_dump()
        )
        
        # For manual source, we update fields if they have values
        manual_fields = {}
        for field in ["min_players", "max_players", "playing_time", "weight", "description"]:
            if getattr(data, field) is not None:
                manual_fields[field] = getattr(data, field)
        if data.genres:
            existing_genres = set(existing.get("genres", []))
            manual_fields["genres"] = list(existing_genres | set(data.genres))
        if data.best_player_count:
            existing_best = set(existing.get("best_player_count", []))
            manual_fields["best_player_count"] = list(existing_best | set(data.best_player_count))
        
        if manual_fields:
            if "$set" not in merge_update:
                merge_update["$set"] = {}
            merge_update["$set"].update(manual_fields)
        
        # Apply update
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
        "metadata_sources": [{
            "source": "manual",
            "data": data.model_dump(),
            "last_updated": now_iso()
        }],
        "bgg_id": None,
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

@api_router.get("/boardgames", response_model=List[BoardGameResponse])
async def get_boardgames(
    search: Optional[str] = None,
    min_players: Optional[int] = None,
    max_players: Optional[int] = None,
    min_weight: Optional[float] = None,
    max_weight: Optional[float] = None,
    min_time: Optional[int] = None,
    max_time: Optional[int] = None,
    genres: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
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
    
    games = await db.boardgames.find(query, {"_id": 0}).to_list(500)
    return [BoardGameResponse(**g) for g in games]

@api_router.get("/boardgames/{game_id}", response_model=BoardGameResponse)
async def get_boardgame(game_id: str, current_user: dict = Depends(get_current_user)):
    game = await db.boardgames.find_one({"id": game_id}, {"_id": 0})
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")
    return BoardGameResponse(**game)

@api_router.get("/boardgames/{game_id}/sources")
async def get_boardgame_sources(game_id: str, current_user: dict = Depends(get_current_user)):
    """Get metadata sources for a game to verify deduplication."""
    game = await db.boardgames.find_one({"id": game_id}, {"_id": 0})
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")
    
    return {
        "id": game["id"],
        "canonical_name": game["canonical_name"],
        "bgg_id": game.get("bgg_id"),
        "metadata_sources": game.get("metadata_sources", []),
        "source_count": len(game.get("metadata_sources", [])),
        "has_manual": any(s["source"] == "manual" for s in game.get("metadata_sources", [])),
        "has_bgg": any(s["source"] == "boardgamegeek" for s in game.get("metadata_sources", []))
    }

@api_router.get("/boardgames/check-duplicate/{name}")
async def check_duplicate(name: str, current_user: dict = Depends(get_current_user)):
    """Check if a game name would be considered a duplicate."""
    existing = await find_matching_game(name)
    if existing:
        return {
            "is_duplicate": True,
            "existing_game": {
                "id": existing["id"],
                "canonical_name": existing["canonical_name"],
                "source_count": len(existing.get("metadata_sources", []))
            },
            "normalized_input": normalize_game_name(name),
            "normalized_match": normalize_game_name(existing["canonical_name"])
        }
    return {
        "is_duplicate": False,
        "normalized_input": normalize_game_name(name)
    }

# ==================== USER LIBRARY ENDPOINTS ====================

@api_router.get("/library", response_model=UserLibraryResponse)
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

@api_router.post("/library/{game_id}")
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

@api_router.delete("/library/{game_id}")
async def remove_from_library(game_id: str, current_user: dict = Depends(get_current_user)):
    await db.user_libraries.update_one(
        {"user_id": current_user["id"]},
        {"$pull": {"games": {"board_game_id": game_id}}}
    )
    return {"message": "Game removed from library"}

@api_router.patch("/library/{game_id}/visibility")
async def toggle_visibility(game_id: str, visible: bool = Query(...), current_user: dict = Depends(get_current_user)):
    await db.user_libraries.update_one(
        {"user_id": current_user["id"], "games.board_game_id": game_id},
        {"$set": {"games.$.is_visible": visible}}
    )
    return {"message": "Visibility updated"}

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

# ==================== GAMESESSION ENDPOINTS ====================

@api_router.post("/gamesessions", response_model=GameSessionResponse)
async def create_gamesession(data: GameSessionCreate, current_user: dict = Depends(get_current_user)):
    # Verify play group exists and user is member
    group = await db.playgroups.find_one({"id": data.play_group_id}, {"_id": 0})
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(m["user_id"] == current_user["id"] for m in group["members"]):
        raise HTTPException(status_code=403, detail="Not a member of this group")
    
    session_id = generate_id()
    
    # Initialize participants from group members
    participants = [
        {"user_id": m["user_id"], "status": "accepted" if m["user_id"] == current_user["id"] else "pending", "responded_at": now_iso() if m["user_id"] == current_user["id"] else None}
        for m in group["members"]
    ]
    
    # Build date poll if needed
    date_poll = None
    if data.date_selection_type == "poll" and data.date_options:
        date_poll = {
            "id": generate_id(),
            "poll_type": "date",
            "options": [{"id": generate_id(), "date": opt.date, "time": opt.time} for opt in data.date_options],
            "votes": []
        }
    
    # Build game poll if needed
    game_poll = None
    if data.game_selection_type == "poll" and data.game_options:
        game_poll = {
            "id": generate_id(),
            "poll_type": "boardgame",
            "options": [{"id": generate_id(), "board_game_id": gid} for gid in data.game_options],
            "votes": []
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
        "final_board_game_id": data.fixed_board_game_id if data.game_selection_type == "fixed" else None,
        "created_at": now_iso()
    }
    
    await db.gamesessions.insert_one(session)
    
    # Send notifications to participants
    for p in participants:
        if p["user_id"] != current_user["id"]:
            await create_notification(
                p["user_id"],
                "session_invite",
                "New Game Session",
                f"You've been invited to a game session in {group['name']}",
                {"session_id": session_id, "group_id": data.play_group_id}
            )
    
    return GameSessionResponse(**session)

@api_router.get("/gamesessions", response_model=List[GameSessionResponse])
async def get_gamesessions(
    group_id: Optional[str] = None,
    status: Optional[str] = None,
    include_closed: bool = False,
    current_user: dict = Depends(get_current_user)
):
    query = {"participants.user_id": current_user["id"]}
    if group_id:
        query["play_group_id"] = group_id
    if status:
        query["status"] = status
    elif not include_closed:
        query["status"] = {"$nin": ["closed", "cancelled"]}
    
    sessions = await db.gamesessions.find(query, {"_id": 0}).sort("created_at", -1).to_list(100)
    return [GameSessionResponse(**s) for s in sessions]

@api_router.get("/gamesessions/{session_id}", response_model=GameSessionResponse)
async def get_gamesession(session_id: str, current_user: dict = Depends(get_current_user)):
    session = await db.gamesessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if not any(p["user_id"] == current_user["id"] for p in session["participants"]):
        raise HTTPException(status_code=403, detail="Not a participant of this session")
    return GameSessionResponse(**session)

@api_router.post("/gamesessions/{session_id}/respond")
async def respond_to_session(session_id: str, response: ParticipantResponse, current_user: dict = Depends(get_current_user)):
    session = await db.gamesessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    
    participant = next((p for p in session["participants"] if p["user_id"] == current_user["id"]), None)
    if not participant:
        raise HTTPException(status_code=403, detail="Not a participant of this session")
    
    await db.gamesessions.update_one(
        {"id": session_id, "participants.user_id": current_user["id"]},
        {"$set": {"participants.$.status": response.status, "participants.$.responded_at": now_iso()}}
    )
    
    # Check if all have responded
    updated = await db.gamesessions.find_one({"id": session_id}, {"_id": 0})
    all_responded = all(p["status"] != "pending" for p in updated["participants"])
    
    if all_responded and updated["status"] == "voting":
        # Auto-close if no polls or all votes in
        await check_and_close_session(session_id)
    
    return {"message": "Response recorded"}

@api_router.post("/gamesessions/{session_id}/vote/date")
async def vote_date(session_id: str, vote: VoteRequest, current_user: dict = Depends(get_current_user)):
    session = await db.gamesessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session["status"] != "voting":
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.get("date_poll"):
        raise HTTPException(status_code=400, detail="No date poll for this session")
    
    # Remove existing vote
    await db.gamesessions.update_one(
        {"id": session_id},
        {"$pull": {"date_poll.votes": {"user_id": current_user["id"]}}}
    )
    
    # Add new vote
    await db.gamesessions.update_one(
        {"id": session_id},
        {"$push": {"date_poll.votes": {"user_id": current_user["id"], "option_id": vote.option_id, "voted_at": now_iso()}}}
    )
    
    await check_and_close_session(session_id)
    return {"message": "Vote recorded"}

@api_router.post("/gamesessions/{session_id}/vote/game")
async def vote_game(session_id: str, vote: VoteRequest, current_user: dict = Depends(get_current_user)):
    session = await db.gamesessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session["status"] != "voting":
        raise HTTPException(status_code=400, detail="Session is not in voting status")
    if not session.get("game_poll"):
        raise HTTPException(status_code=400, detail="No game poll for this session")
    
    # Remove existing vote
    await db.gamesessions.update_one(
        {"id": session_id},
        {"$pull": {"game_poll.votes": {"user_id": current_user["id"]}}}
    )
    
    # Add new vote
    await db.gamesessions.update_one(
        {"id": session_id},
        {"$push": {"game_poll.votes": {"user_id": current_user["id"], "option_id": vote.option_id, "voted_at": now_iso()}}}
    )
    
    await check_and_close_session(session_id)
    return {"message": "Vote recorded"}

async def check_and_close_session(session_id: str):
    """Check if session should be closed and finalize if so."""
    session = await db.gamesessions.find_one({"id": session_id}, {"_id": 0})
    if not session or session["status"] != "voting":
        return
    
    accepted_users = [p["user_id"] for p in session["participants"] if p["status"] == "accepted"]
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
                winner_opt = next((o for o in session["date_poll"]["options"] if o["id"] == winner_id), None)
                if winner_opt:
                    final_date = winner_opt["date"]
        
        if session.get("game_poll"):
            vote_counts = {}
            for v in session["game_poll"]["votes"]:
                vote_counts[v["option_id"]] = vote_counts.get(v["option_id"], 0) + 1
            if vote_counts:
                winner_id = max(vote_counts, key=vote_counts.get)
                winner_opt = next((o for o in session["game_poll"]["options"] if o["id"] == winner_id), None)
                if winner_opt:
                    final_game = winner_opt["board_game_id"]
        
        await db.gamesessions.update_one(
            {"id": session_id},
            {"$set": {"status": "closed", "final_date": final_date, "final_board_game_id": final_game}}
        )

@api_router.patch("/gamesessions/{session_id}/cancel")
async def cancel_session(session_id: str, current_user: dict = Depends(get_current_user)):
    session = await db.gamesessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="GameSession not found")
    if session["created_by"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Only creator can cancel session")
    
    await db.gamesessions.update_one({"id": session_id}, {"$set": {"status": "cancelled"}})
    
    # Notify participants
    for p in session["participants"]:
        if p["user_id"] != current_user["id"]:
            await create_notification(
                p["user_id"],
                "session_cancelled",
                "Game Session Cancelled",
                "A game session you were part of has been cancelled",
                {"session_id": session_id}
            )
    
    return {"message": "Session cancelled"}

# ==================== NOTIFICATION ENDPOINTS ====================

@api_router.get("/notifications", response_model=List[NotificationResponse])
async def get_notifications(unread_only: bool = False, current_user: dict = Depends(get_current_user)):
    query = {"user_id": current_user["id"]}
    if unread_only:
        query["read"] = False
    notifications = await db.notifications.find(query, {"_id": 0}).sort("created_at", -1).to_list(50)
    return [NotificationResponse(**n) for n in notifications]

@api_router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str, current_user: dict = Depends(get_current_user)):
    result = await db.notifications.update_one(
        {"id": notification_id, "user_id": current_user["id"]},
        {"$set": {"read": True}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"message": "Marked as read"}

@api_router.patch("/notifications/read-all")
async def mark_all_read(current_user: dict = Depends(get_current_user)):
    await db.notifications.update_many(
        {"user_id": current_user["id"], "read": False},
        {"$set": {"read": True}}
    )
    return {"message": "All notifications marked as read"}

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
    client.close()
