from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import List, Literal, Optional
from app.models.notification import NotificationSettings
from app.models.common import OAuthAccount

# User Models


class NewUser(BaseModel):
    """Used to persist a new user in the db"""

    id: uuid.UUID
    email: EmailStr
    password_hash: str
    nickname: str
    avatar_url: Optional[str] = None
    theme_preference: Optional[str] = None
    bgg_username: Optional[str] = None
    is_email_verified: Optional[bool] = None


# ---


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    nickname: str


class UserUpdate(BaseModel):
    avatar_url: Optional[str] = None
    theme_preference: Optional[Literal["dark", "light"]] = None
    notification_settings: Optional[NotificationSettings] = None
    bgg_username: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    email: str
    nickname: str
    avatar_url: Optional[str] = None
    theme_preference: str = "dark"
    notification_settings: NotificationSettings
    bgg_username: Optional[str] = None
    # created_at: str


class UserBase(BaseModel):
    email: EmailStr
    nickname: str
    avatar_url: Optional[str] = None
    theme_preference: Literal["dark", "light"] = "dark"
    notification_settings: NotificationSettings = Field(
        default_factory=NotificationSettings
    )
    bgg_username: Optional[str] = None
    oauth_accounts: List[OAuthAccount] = []
