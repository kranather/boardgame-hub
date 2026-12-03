import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base


class ImportJobTable(Base):
    """The BGG collection import of a user: one row per user, the last one
    (F4-06). Until it was a table the state lived in process memory and was
    lost at every restart."""
    __tablename__ = "import_jobs"

    user_id:       Mapped[uuid.UUID]     = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE", name="fk_import_jobs_user_id"), primary_key=True)
    status:        Mapped[str]           = mapped_column(Text, nullable=False)  # running | done | error
    total:         Mapped[int]           = mapped_column(Integer, nullable=False, default=0)
    processed:     Mapped[int]           = mapped_column(Integer, nullable=False, default=0)
    imported:      Mapped[int]           = mapped_column(Integer, nullable=False, default=0)
    skipped:       Mapped[int]           = mapped_column(Integer, nullable=False, default=0)
    errors:        Mapped[int]           = mapped_column(Integer, nullable=False, default=0)
    # names of the games added (at most 200), shown at the end of the import
    games:         Mapped[list]          = mapped_column(JSONB, nullable=False, default=list)
    error_message: Mapped[str | None]    = mapped_column(Text, nullable=True)
    started_at:    Mapped[datetime]      = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at:    Mapped[datetime]      = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
