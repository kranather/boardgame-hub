from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from litellm import BaseModel, Enum
from pydantic import ConfigDict, field_validator

from app.helpers.helper_service import now_iso

class RecommendType(Enum):
    BEST = "Best"
    RECOMMENDED = "Recommended"
    NOT_RECOMMENDED = "Not Recommended"
    
class MetadataSourceType(Enum):
    MANUAL = "manual"
    BOARDGAMEGEEK = "boardgamegeek"
    OTHER = "other"

class MetadataSourceDb(BaseModel):
    source: MetadataSourceType
    data: Dict[str, Any]
    last_updated: datetime
    
class BoardGameDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    canonical_name: str
    min_players: Optional[int] = None
    max_players: Optional[int] = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str] = []
    categories: List[str] = []
    weight: Optional[float] = None
    average_rating: Optional[float] = None
    playing_time: Optional[int] = None
    year_released: Optional[int] = None
    image_url: Optional[str] = None
    description: Optional[str] = None
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: Optional[str] = None
    created_at: datetime

    @field_validator('player_count', mode='before')
    @classmethod
    def coerce_player_count(cls, v):
        """JSONB comes back as {str: str}, convert to {int: RecommendType}."""
        if not v:
            return v
        return {int(k): RecommendType(val) for k, val in v.items()}

class NewBoardGameDb(BaseModel):
    """Used to persist a new boardgame in the db"""
    model_config = ConfigDict(extra="ignore")
    id: uuid.UUID
    canonical_name: str
    min_players: Optional[int] = None
    max_players: Optional[int] = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str] = []
    categories: List[str] = []
    weight: float| None = None
    average_rating: Optional[float] = None
    playing_time: Optional[int] = None
    year_released: Optional[int] = None
    image_url: Optional[str] = None
    description: Optional[str] = None
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: Optional[str] = None
    created_at: datetime = now_iso()
    
class UpdateBoardGameDb(BaseModel):
    """Used to persist changes on a boardgame in the db"""
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    #canonical_name: str = None
    min_players: Optional[int] = None
    max_players: Optional[int] = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str] = []
    categories: List[str] = []
    weight: Optional[float] = None
    average_rating: Optional[float] = None
    playing_time: Optional[int] = None
    year_released: Optional[int] = None
    image_url: Optional[str] = None
    description: Optional[str] = None
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: Optional[str] = None
    
class BoardGameFilter(BaseModel):
    game_ids: List[uuid.UUID] | None = None
    canonical_name: str | None = None
    min_players: int | None = None
    max_players: int | None = None
    min_weight: float | None = None
    max_weight: float | None = None
    min_time: int | None = None
    max_time: int | None = None
    genres: List[str] | None = None 
