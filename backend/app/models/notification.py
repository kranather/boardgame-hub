from typing import Any, Dict
from pydantic import BaseModel, ConfigDict


class NotificationSettings(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    email_enabled: bool = False
    in_app_enabled: bool = True


# Notification Models
class NotificationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    user_id: str
    notification_type: str
    title: str
    message: str
    data: Dict[str, Any] = {}
    read: bool = False
    created_at: str
