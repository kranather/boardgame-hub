import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Text, DateTime, Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base
from app.repositories.models.notification_repo import NotificationType


class NotificationTable(Base):
    __tablename__ = "notifications"

    id:                Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id:           Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE", name="fk_notifications_user_id"), nullable=False, index=True)
    notification_type: Mapped[NotificationType] = mapped_column(SAEnum(NotificationType), nullable=False)
    title:             Mapped[str]            = mapped_column(Text, nullable=False)
    message:           Mapped[str]            = mapped_column(Text, nullable=False)
    read:              Mapped[bool]           = mapped_column(Boolean, nullable=False, default=False)
    created_at:        Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False)

    # {"session_id": "...", "group_id": "..."} or null
    data:              Mapped[dict | None]    = mapped_column(JSONB, nullable=True)