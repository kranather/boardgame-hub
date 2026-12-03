import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ImportJobDb(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: uuid.UUID
    status: str  # running | done | error
    total: int = 0
    processed: int = 0
    imported: int = 0
    skipped: int = 0
    errors: int = 0
    games: list[str] = []
    error_message: str | None = None
    started_at: datetime
    updated_at: datetime


class ImportJobProgress(BaseModel):
    """What the running import writes after each batch, and at the end."""
    status: str | None = None
    total: int | None = None
    processed: int | None = None
    imported: int | None = None
    skipped: int | None = None
    errors: int | None = None
    games: list[str] | None = None
    error_message: str | None = None
