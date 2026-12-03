import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.orm_models.base import Base


class PlayGroupTable(Base):
    __tablename__ = "playgroups"

    id:          Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name:        Mapped[str]       = mapped_column(Text, nullable=False)
    created_by:  Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", name="fk_playgroups_created_by"), nullable=False)
    created_at:  Mapped[datetime]  = mapped_column(DateTime(timezone=True), nullable=False)

    # Members and invitations are rows of their own (F6-01a), loaded with the
    # group; the oldest member first.
    members: Mapped[list["PlayGroupMemberTable"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        order_by="(PlayGroupMemberTable.joined_at, PlayGroupMemberTable.user_id)",
    )
    invitations: Mapped[list["PlayGroupInvitationTable"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        order_by="(PlayGroupInvitationTable.created_at, PlayGroupInvitationTable.id)",
    )


class PlayGroupMemberTable(Base):
    __tablename__ = "playgroup_members"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'member')", name="ck_playgroup_members_role"),
        # "which groups is this user in" (the primary key serves the other way)
        Index("ix_playgroup_members_user_id", "user_id"),
    )

    playgroup_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("playgroups.id", name="fk_playgroup_members_playgroup_id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_playgroup_members_user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    role:            Mapped[str]        = mapped_column(Text, nullable=False)
    joined_at:       Mapped[datetime]   = mapped_column(DateTime(timezone=True), nullable=False)
    preferred_color: Mapped[str | None] = mapped_column(Text, nullable=True)


class PlayGroupInvitationTable(Base):
    __tablename__ = "playgroup_invitations"
    __table_args__ = (
        Index("ix_playgroup_invitations_playgroup_id", "playgroup_id"),
        Index("ix_playgroup_invitations_created_by", "created_by"),
        # joining with a code looks only at the invitations not used yet
        Index("ix_playgroup_invitations_code_unused", "code", postgresql_where=text("NOT used")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    playgroup_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("playgroups.id", name="fk_playgroup_invitations_playgroup_id", ondelete="CASCADE"),
        nullable=False,
    )
    code: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_playgroup_invitations_created_by", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    used_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_playgroup_invitations_used_by", ondelete="SET NULL"),
        nullable=True,
    )
