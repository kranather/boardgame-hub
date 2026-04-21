from datetime import datetime
from enum import Enum
import uuid
from pydantic import BaseModel, ConfigDict

from app.helpers.helper_service import now_iso

# Notification Models

class NotificationType(Enum):
    SESSION_CANCELLED = "session_cancelled"
    SESSION_INVITE = "session_invite"
    SESSION_TIE_BREAK = "session_tie_break"
    SESSION_CLOSED = "session_closed"
    GROUP_INVITE = "group_invite"
    GROUP_INVITE_RESPONSE = "group_invite_response"

class NotificationDataDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    session_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None
    invited_by_user_id: uuid.UUID | None = None

class NotificationDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    notification_type: NotificationType
    title: str
    message: str
    data: NotificationDataDb | None
    read: bool = False
    created_at: datetime

class NewNotificationDb(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: uuid.UUID
    user_id: uuid.UUID
    notification_type: NotificationType
    title: str
    message: str
    data: NotificationDataDb | None
    read: bool = False
    created_at: datetime = now_iso()

class NotificationFilter(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: uuid.UUID
    read: bool | None = None