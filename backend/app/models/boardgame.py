# BoardGame Models
from datetime import datetime
from typing import Any, Dict, List
import uuid
from pydantic import BaseModel, ConfigDict

from app.repositories.models.boardgame_repo import MetadataSourceType, RecommendType

class MetadataSource(BaseModel):
    model_config = ConfigDict(extra="ignore",from_attributes=True)
    source: MetadataSourceType 
    data: Dict[str, Any]
    last_updated: datetime


class BoardGameCreate(BaseModel):
    canonical_name: str
    min_players: int | None = None
    max_players: int | None = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str]| None = []
    categories: List[str]| None = []
    weight: float| None = None
    playing_time: int| None = None
    year_released: int| None = None
    image_url: str| None = None
    description: str| None = None


class BoardGameResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    canonical_name: str
    min_players: int| None = None
    max_players: int| None = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str] = []
    categories: List[str] = []
    weight: float| None = None
    average_rating: float| None = None
    playing_time: int| None = None
    year_released: int| None = None
    image_url: str| None = None
    description: str| None = None
    metadata_sources: List[MetadataSource] = []
    bgg_id: str| None = None
    subtype: str| None = None
    parent_bgg_id: str| None = None


class UserBoardGameEntry(BaseModel):
    boardgame_id: str
    is_visible: bool = True
    added_at: str


class GameOwnerResponse(BaseModel):
    user_id: uuid.UUID
    nickname: str
    preferred_color: str | None = None
    is_me: bool


class AvailableGameResponse(BoardGameResponse):
    incompatible: bool  # min_players greater than the group size
    is_best: bool  # BGG "best" player count matches the group size
    owners: List[GameOwnerResponse]
    # Editions of the same game share it (normalize_game_name of the name, F5-15):
    # the session wizard shows them as one entry.
    edition_group: str


class AvailableGamesResponse(BaseModel):
    group_size: int
    games: List[AvailableGameResponse]


class LibraryGameResponse(BoardGameResponse):
    # False = hidden from the games offered when creating a session
    # (see /gamesessions/available-games).
    is_visible: bool = True


class UserLibraryResponse(BaseModel):
    games: List[LibraryGameResponse]
    total: int


class BoardGame(BaseModel):
    id: str
    canonical_name: str
    min_players: int| None = None
    max_players: int| None = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str] = []
    categories: List[str] = []
    weight: float| None = None
    playing_time: int| None = None
    year_released: int| None = None
    image_url: str| None = None
    description: str| None = None
    metadata_sources: List[MetadataSource] = []
    bgg_id: str| None = None
    created_at: str
       
class BoardGameMetadataResponse(BaseModel):
    id: str
    canonical_name: str
    bgg_id: str | None = None
    metadata_sources: List[MetadataSource] = []
    source_count: int
    has_manual: bool
    has_bgg: bool

class ExistingGameSummary(BaseModel):
    id: str
    canonical_name: str
    source_count: int

class CheckDuplicateResponse(BaseModel):
    is_duplicate: bool
    existing_game: ExistingGameSummary | None = None
    normalized_input: str
    normalized_match: str | None = None
