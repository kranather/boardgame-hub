from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from litellm import BaseModel
from pydantic import ConfigDict

from helper_service import now_iso

class MetadataSourceDb(BaseModel):
    source: Literal["manual", "boardgamegeek", "other"]
    data: Dict[str, Any]
    last_updated: datetime
    
class BoardGameDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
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
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: Optional[str] = None
    created_at: datetime
    
class NewBoardGameDb(BaseModel):
    """Used to persist a new boardgame in the db"""
    model_config = ConfigDict(extra="ignore")
    id: uuid.UUID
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
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: Optional[str] = None
    created_at: datetime = now_iso()
    
class UpdateBoardGameDb(BaseModel):
    """Used to persist changes on a boardgame in the db"""
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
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
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: Optional[str] = None
    
    
    