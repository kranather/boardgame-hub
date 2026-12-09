from datetime import datetime
from typing import Any, Dict, List
import uuid

from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, field_validator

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
    min_players: int | None = None
    max_players: int | None = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str] = []
    categories: List[str] = []
    weight: float | None = None
    average_rating: float | None = None
    playing_time: int | None = None
    year_released: int | None = None
    image_url: str | None = None
    thumbnail_url: str | None = None
    description: str | None = None
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: str | None = None
    subtype: str | None = None
    parent_bgg_id: str | None = None
    created_at: datetime

    @field_validator("genres", "categories", mode="before")
    @classmethod
    def null_list_is_empty(cls, v):
        """The columns are nullable and have no default in the database: a
        row with NULL must not make the whole game unreadable (F4-13)."""
        return [] if v is None else v

    @field_validator("player_count", mode="before")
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
    min_players: int | None = None
    max_players: int | None = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str] = []
    categories: List[str] = []
    weight: float | None = None
    average_rating: float | None = None
    playing_time: int | None = None
    year_released: int | None = None
    image_url: str | None = None
    thumbnail_url: str | None = None
    description: str | None = None
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: str | None = None
    subtype: str | None = None
    parent_bgg_id: str | None = None
    created_at: datetime = Field(default_factory=now_iso)


class UpdateBoardGameDb(BaseModel):
    """Used to persist changes on a boardgame in the db"""

    model_config = ConfigDict(extra="ignore", from_attributes=True)
    # canonical_name: str = None
    min_players: int | None = None
    max_players: int | None = None
    player_count: Dict[int, RecommendType] | None = None
    genres: List[str] = []
    categories: List[str] = []
    weight: float | None = None
    average_rating: float | None = None
    playing_time: int | None = None
    year_released: int | None = None
    image_url: str | None = None
    thumbnail_url: str | None = None
    description: str | None = None
    metadata_sources: List[MetadataSourceDb] = []
    bgg_id: str | None = None
    subtype: str | None = None
    parent_bgg_id: str | None = None


class BoardGameNameEntry(BaseModel):
    """Lightweight projection used for name-based deduplication."""
    id: uuid.UUID
    canonical_name: str
    bgg_id: str | None = None
    year_released: int | None = None


class BoardGameFilter(BaseModel):
    game_ids: List[uuid.UUID] | None = None
    canonical_name: str | None = None
    # games playable with exactly this many players: min <= N <= max (GH-13)
    players: int | None = None
    # with `players`: only the games that BGG voters rate "Best" at N
    best_only: bool = False
    min_players: int | None = None
    max_players: int | None = None
    min_weight: float | None = None
    max_weight: float | None = None
    min_time: int | None = None
    max_time: int | None = None
    genres: List[str] | None = None
