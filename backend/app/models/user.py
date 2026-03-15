from pydantic import BaseModel, ConfigDict, EmailStr
from typing import Literal, Optional
from app.models.notification import NotificationSettings

# User Models

class UserCreate(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    email: EmailStr
    password: str
    nickname: str


class UserUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    avatar_url: Optional[str] = None
    theme_preference: Optional[Literal["dark", "light"]] = None
    notification_settings: Optional[NotificationSettings] = None
    bgg_username: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: str
    email: str
    nickname: str
    avatar_url: Optional[str] = None
    theme_preference: str = "dark"
    notification_settings: NotificationSettings
    bgg_username: Optional[str] = None
