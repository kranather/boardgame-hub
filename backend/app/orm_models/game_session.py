import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base
from app.repositories.models.game_session_repo import GameSessionSelectionType, GameSessionState


class GameSessionTable(Base):
    __tablename__ = "gamesessions"
    # GIN for the containment search (@>) on the participants (F4-15)
    __table_args__ = (
        # the sessions of a group; also what the ON DELETE CASCADE of the foreign key uses
        Index("ix_gamesessions_play_group_id", "play_group_id"),
        # the deadline scheduler: status = VOTING and deadline passed, oldest first (F4-16)
        Index("ix_gamesessions_status_deadline", "status", "deadline"),
        Index("ix_gamesessions_participants_gin", "participants", postgresql_using="gin",
              postgresql_ops={"participants": "jsonb_path_ops"}),
    )

    id:                  Mapped[uuid.UUID]              = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    play_group_id:       Mapped[uuid.UUID]              = mapped_column(UUID(as_uuid=True), ForeignKey("playgroups.id", ondelete="CASCADE", name="fk_gamesessions_play_group_id"), nullable=False)
    created_by:          Mapped[uuid.UUID]              = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", name="fk_gamesessions_created_by"), nullable=False)
    created_at:          Mapped[datetime]               = mapped_column(DateTime(timezone=True), nullable=False)

    status:              Mapped[GameSessionState]       = mapped_column(SAEnum(GameSessionState), nullable=False)
    deadline:            Mapped[datetime | None]        = mapped_column(DateTime(timezone=True), nullable=True)

    date_selection_type: Mapped[GameSessionSelectionType] = mapped_column(SAEnum(GameSessionSelectionType), nullable=False)
    game_selection_type: Mapped[GameSessionSelectionType] = mapped_column(SAEnum(GameSessionSelectionType), nullable=False)

    fixed_date:          Mapped[datetime | None]        = mapped_column(DateTime(timezone=True), nullable=True)
    fixed_boardgame_id:  Mapped[uuid.UUID | None]       = mapped_column(UUID(as_uuid=True), ForeignKey("boardgames.id", name="fk_gamesessions_fixed_boardgame_id"), nullable=True)
    fixed_expansion_ids: Mapped[list | None]            = mapped_column(JSONB, nullable=True, default=list)
    final_date:          Mapped[datetime | None]        = mapped_column(DateTime(timezone=True), nullable=True)
    final_boardgame_id:  Mapped[uuid.UUID | None]       = mapped_column(UUID(as_uuid=True), ForeignKey("boardgames.id", name="fk_gamesessions_final_boardgame_id"), nullable=True)

    summary:             Mapped[str | None]             = mapped_column(Text, nullable=True)

    # Nested structures stored as JSONB
    participants:        Mapped[list]                   = mapped_column(JSONB, nullable=False, default=list)
    date_options:        Mapped[list | None]            = mapped_column(JSONB, nullable=True)
    date_poll:           Mapped[dict | None]            = mapped_column(JSONB, nullable=True)
    game_poll:           Mapped[dict | None]            = mapped_column(JSONB, nullable=True)