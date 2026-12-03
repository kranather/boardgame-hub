import uuid
from datetime import datetime, time

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Index, SmallInteger, Text, Time, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.orm_models.base import Base
from app.repositories.models.game_session_repo import GameSessionSelectionType, GameSessionState


DATE_POLL = "date"
GAME_POLL = "boardgame"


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

    # The polls are rows of their own (F6-01c): at most one of each kind, with
    # their options and votes, loaded with the session
    polls: Mapped[list["SessionPollTable"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )

    # What the rest of the code reads (GameSessionDb.date_poll / game_poll),
    # in the shape the JSONB columns had: the poll, or None if there is none.
    def _poll(self, poll_type: str) -> "SessionPollTable | None":
        return next((p for p in self.polls if p.poll_type == poll_type), None)

    @property
    def date_poll(self) -> "SessionPollTable | None":
        return self._poll(DATE_POLL)

    @property
    def game_poll(self) -> "SessionPollTable | None":
        return self._poll(GAME_POLL)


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


class SessionPollTable(Base):
    """The date poll or the game poll of a session (F6-01c)."""
    __tablename__ = "session_polls"
    __table_args__ = (
        CheckConstraint("poll_type IN ('date', 'boardgame')", name="ck_session_polls_poll_type"),
        UniqueConstraint("gamesession_id", "poll_type", name="uq_session_polls_gamesession_id_poll_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    gamesession_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("gamesessions.id", name="fk_session_polls_gamesession_id", ondelete="CASCADE"),
        nullable=False,
    )
    poll_type: Mapped[str] = mapped_column(Text, nullable=False)

    options: Mapped[list["PollOptionTable"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        order_by="PollOptionTable.position",
    )

    @property
    def votes(self) -> list["PollVoteTable"]:
        """Every vote of the poll, oldest first (the shape of the old JSONB)."""
        return sorted(
            (v for o in self.options for v in o.votes),
            key=lambda v: (v.voted_at, str(v.user_id), str(v.option_id)),
        )


class PollOptionTable(Base):
    """An option of a poll: a day (with an optional time) or a game with its
    expansions."""
    __tablename__ = "poll_options"
    __table_args__ = (
        # a day or a game, never both and never neither
        CheckConstraint(
            "(option_date IS NOT NULL) <> (boardgame_id IS NOT NULL)", name="ck_poll_options_date_or_game"
        ),
        Index("ix_poll_options_poll_id", "poll_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    poll_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("session_polls.id", name="fk_poll_options_poll_id", ondelete="CASCADE"),
        nullable=False,
    )
    # order of the options as they were added
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    date: Mapped[datetime | None] = mapped_column("option_date", DateTime(timezone=True), nullable=True)
    time: Mapped[time | None] = mapped_column("option_time", Time, nullable=True)
    boardgame_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("boardgames.id", name="fk_poll_options_boardgame_id"),
        nullable=True,
    )
    expansion_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, default=list, server_default=text("'{}'")
    )

    votes: Mapped[list["PollVoteTable"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )


class PollVoteTable(Base):
    """A user's vote for an option; a user may vote for several options of a
    poll, once each."""
    __tablename__ = "poll_votes"
    __table_args__ = (
        # "the votes of this user", for withdrawing and deleting an account
        Index("ix_poll_votes_user_id", "user_id"),
    )

    option_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("poll_options.id", name="fk_poll_votes_option_id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_poll_votes_user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    # the expansions the user wants with the game (game polls only)
    expansion_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, default=list, server_default=text("'{}'")
    )
    voted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
