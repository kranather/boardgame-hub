from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import  List, Literal, Optional
from app.models.notification import NotificationSettings
from app.models.common import OAuthAccount

# User Models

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
    model_config = ConfigDict(extra="ignore")
    id: str
    email: str
    nickname: str
    avatar_url: Optional[str] = None
    theme_preference: str = "dark"
    notification_settings: NotificationSettings
    bgg_username: Optional[str] = None
    created_at: str

class UserBase(BaseModel):
    email: EmailStr
    nickname: str
    avatar_url: Optional[str] = None
    theme_preference: Literal["dark", "light"] = "dark"
    notification_settings: NotificationSettings = Field(default_factory=NotificationSettings)
    bgg_username: Optional[str] = None
    oauth_accounts: List[OAuthAccount] = []