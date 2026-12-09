import uuid
from datetime import datetime

from sqlalchemy import ARRAY, Float, Index, Integer, String, Text, DateTime, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base


class BoardGameTable(Base):
    __tablename__ = "boardgames"
    # Partial unique index created by migration 20260413_add_unique_index_bgg_id_boardgames.
    # Declared here so Alembic autogenerate does not propose dropping it; inserts
    # must repeat the predicate in ON CONFLICT (see PostgresBoardGameRepository.create).
    __table_args__ = (
        Index(
            "boardgames_bgg_id_unique",
            "bgg_id",
            unique=True,
            postgresql_where=text("bgg_id IS NOT NULL"),
        ),
        # the name deduplication looks games up by normalized name (F4-05)
        Index("ix_boardgames_normalized_name", "normalized_name"),
    )

    id:                 Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    canonical_name:     Mapped[str]             = mapped_column(Text, nullable=False)
    # normalize_game_name(canonical_name), written on create (F4-05)
    normalized_name:    Mapped[str]             = mapped_column(Text, nullable=False)
    min_players:        Mapped[int | None]      = mapped_column(Integer, nullable=True)
    max_players:        Mapped[int | None]      = mapped_column(Integer, nullable=True)
    player_count:       Mapped[dict | None]      = mapped_column(JSONB, nullable=True, default=None)
    genres:             Mapped[list | None]     = mapped_column(ARRAY(Text), nullable=True, default=list)
    categories:         Mapped[list | None]     = mapped_column(ARRAY(Text), nullable=True, default=list)
    weight:             Mapped[float | None]    = mapped_column(Float, nullable=True)
    average_rating:     Mapped[float | None]    = mapped_column(Float, nullable=True)
    playing_time:       Mapped[int | None]      = mapped_column(Integer, nullable=True)
    year_released:      Mapped[int | None]      = mapped_column(Integer, nullable=True)
    image_url:          Mapped[str | None]      = mapped_column(Text, nullable=True)
    # BGG <thumbnail> (about 200x150), for lists and the first paint (GH-12)
    thumbnail_url:      Mapped[str | None]      = mapped_column(Text, nullable=True)
    description:        Mapped[str | None]      = mapped_column(Text, nullable=True)
    metadata_sources:   Mapped[list]            = mapped_column(JSONB, nullable=False, default=list)
    bgg_id:             Mapped[str | None]      = mapped_column(String, nullable=True)
    subtype:            Mapped[str | None]      = mapped_column(String, nullable=True)
    parent_bgg_id:      Mapped[str | None]      = mapped_column(String, nullable=True)
    created_at:         Mapped[datetime]        = mapped_column(DateTime(timezone=True), nullable=False)