import uuid
from datetime import datetime
from typing import Any, Dict
from pydantic import BaseModel, ConfigDict


class NotificationSettings(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    email_enabled: bool = True
    in_app_enabled: bool = True


class NotificationDataResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    session_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None
    invited_by_user_id: uuid.UUID | None = None
    invite_response: str | None = None


# Notification Models
class NotificationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    notification_type: str
    title: str
    message: str
    data: NotificationDataResponse | None = None
    read: bool = False
    created_at: datetime
