import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Index, SmallInteger, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.orm_models.base import Base
from app.repositories.models.game_session_repo import GameSessionSelectionType, GameSessionState


class GameSessionTable(Base):
    __tablename__ = "gamesessions"
    __table_args__ = (
        # the sessions of a group; also what the ON DELETE CASCADE of the foreign key uses
        Index("ix_gamesessions_play_group_id", "play_group_id"),
        # the deadline scheduler: status = VOTING and deadline passed, oldest first (F4-16)
        Index("ix_gamesessions_status_deadline", "status", "deadline"),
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

    # The participants are rows of their own (F6-01b), loaded with the session,
    # in the order they were invited (the creator first)
    participants: Mapped[list["SessionParticipantTable"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        order_by="SessionParticipantTable.position",
    )

    # Nested structures stored as JSONB
    date_poll:           Mapped[dict | None]            = mapped_column(JSONB, nullable=True)
    game_poll:           Mapped[dict | None]            = mapped_column(JSONB, nullable=True)


class SessionParticipantTable(Base):
    __tablename__ = "session_participants"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'declined')", name="ck_session_participants_status"
        ),
        # "which sessions is this user in" (the primary key serves the other way)
        Index("ix_session_participants_user_id", "user_id"),
    )

    gamesession_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("gamesessions.id", name="fk_session_participants_gamesession_id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_session_participants_user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    # order of the invitation: the creator is 0
    position:     Mapped[int]             = mapped_column(SmallInteger, nullable=False)
    status:       Mapped[str]             = mapped_column(Text, nullable=False)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
