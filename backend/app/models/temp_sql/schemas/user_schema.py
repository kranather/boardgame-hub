import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, ConfigDict

# --- OAuth ---
class OAuthAccountSchema(BaseModel):
    provider: str
    email: EmailStr
    model_config = ConfigDict(from_attributes=True)

# --- Notification Settings ---
class NotificationSettingsSchema(BaseModel):
    email_enabled: bool
    in_app_enabled: bool
    model_config = ConfigDict(from_attributes=True)

# --- User ---
class UserCreate(BaseModel):
    """Used to create a new user with minimum information(input)"""
    email: EmailStr
    nickname: str
    password_hash: Optional[str] = None

class UserUpdate(BaseModel):
    """Updatable field (all optionals)"""
    avatar_url: Optional[str] = None
    theme_preference: Optional[str] = None
    bgg_username: Optional[str] = None
    is_email_verified: Optional[bool] = None

class UserResponse(BaseModel):
    """Return User Model"""
    id: uuid.UUID
    email: EmailStr
    nickname: str
    avatar_url: Optional[str]
    theme_preference: str
    bgg_username: Optional[str]
    is_email_verified: bool
    created_at: datetime
    oauth_accounts: list[OAuthAccountSchema] = []
    notification_settings: Optional[NotificationSettingsSchema] = None

    model_config = ConfigDict(from_attributes=True)