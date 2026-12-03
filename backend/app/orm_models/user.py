import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, DateTime, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base


class UserTable(Base):
    __tablename__ = "users"
    # Nickname and email uniqueness are case-insensitive: functional indexes
    # on lower(...) replace the plain UNIQUE constraints. See migrations
    # 20260421_case_insensitive_nickname and 20261122_case_insensitive_email.
    # Emails are also stored lowercased (helper_service.normalize_email).
    __table_args__ = (
        Index("ix_users_nickname_lower", func.lower("nickname"), unique=True),
        Index("ix_users_email_lower", func.lower("email"), unique=True),
        # The migrations create a unique *index*, not a unique constraint:
        # declaring it the same way keeps `alembic check` clean (F2-06).
        Index("ix_users_calendar_token", "calendar_token", unique=True),
    )

    id:                    Mapped[uuid.UUID]    = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email:                 Mapped[str]          = mapped_column(Text, nullable=False)
    nickname:              Mapped[str]          = mapped_column(Text, nullable=False)
    password_hash:         Mapped[str]          = mapped_column(Text, nullable=False)
    avatar_url:            Mapped[str | None]   = mapped_column(Text, nullable=True)
    theme_preference:      Mapped[str]          = mapped_column(String, nullable=False, default="light")
    bgg_username:          Mapped[str | None]   = mapped_column(Text, nullable=True)
    is_email_verified:     Mapped[bool]         = mapped_column(Boolean, nullable=False, default=False)
    created_at:            Mapped[datetime]     = mapped_column(DateTime(timezone=True), nullable=False)

    preferred_color:       Mapped[str | None]   = mapped_column(Text, nullable=True)
    # raised by "sign out of all devices": tokens with an older one stop working (F5-10)
    token_version:         Mapped[int]          = mapped_column(Integer, nullable=False, server_default="0", default=0)
    preferred_group_id:    Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        # a deleted group stops being anybody's favourite (F4-17)
        ForeignKey("playgroups.id", ondelete="SET NULL", name="fk_users_preferred_group_id"),
        nullable=True,
    )

    # Stored as JSONB — list of {"provider": "google", "email": "...", "granted_scopes": [...]}
    oauth_accounts:        Mapped[list]         = mapped_column(JSONB, nullable=False, default=list)

    # Stored as JSONB — {"email_enabled": bool, "in_app_enabled": bool} or null
    notification_settings: Mapped[dict | None]  = mapped_column(JSONB, nullable=True)

    # Stable token used by calendar clients (no session cookie support)
    calendar_token:        Mapped[str | None]   = mapped_column(Text, nullable=True)

    # Google Calendar push integration — app creates ONE dedicated calendar
    # per user, populated lazily on the first session reconcile.
    google_calendar_id:                   Mapped[str | None] = mapped_column(Text, nullable=True)
    google_calendar_name:                 Mapped[str]        = mapped_column(Text, nullable=False, default="BoardGameHub - Sessions")
    google_calendar_integration_enabled:  Mapped[bool]       = mapped_column(Boolean, nullable=False, default=False)