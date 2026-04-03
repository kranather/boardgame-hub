from typing import Dict
from pydantic import BaseModel, ConfigDict
from app.repositories.models.boardgame_repo import RecommendType

# ==================== STATUS ====================

class BggStatusResponse(BaseModel):
    token_configured: bool
    message: str

# ==================== SEARCH ====================


class BggSearchResult(BaseModel):
    bgg_id: str
    name: str
    year: str | None = None


class BggSearchResponse(BaseModel):
    results: list[BggSearchResult]
    total: int

# ==================== IMPORT ====================


class BggGameData(BaseModel):
    """Rappresenta i dati grezzi estratti dall'XML di BGG."""

    model_config = ConfigDict(from_attributes=True)

    bgg_id: str
    canonical_name: str
    min_players: int | None = None
    max_players: int | None = None
    player_count: Dict[int, RecommendType] | None = None
    genres: list[str] = []
    categories: list[str] = []
    weight: float | None = None
    average_rating: float | None = None
    playing_time: int | None = None
    year_released: int | None = None
    image_url: str | None = None
    description: str | None = None
    subtype: str | None = None
    parent_bgg_id: str | None = None


# ==================== COLLECTION ====================


class CollectionImportResponse(BaseModel):
    total_found: int
    imported: int
    skipped: int
    errors: int
    games: list[str]


class ImportJobResponse(BaseModel):
    """Real-time status of an async collection import job."""
    status: str = "idle"  # idle | running | done | error
    total: int = 0
    processed: int = 0
    imported: int = 0
    skipped: int = 0
    errors: int = 0
    games: list[str] = []
    error_message: str | None = None

