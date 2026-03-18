# BoardGame Models
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict

from app.repositories.models.boardgame import MetadataSourceType

# class MetadataSource(BaseModel):
#     source: MetadataSourceType
#     data: Dict[str, Any]
#     last_updated: datetime
    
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


class BoardGame(BaseModel):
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
