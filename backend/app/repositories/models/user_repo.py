# --- User ---
from datetime import datetime
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, EmailStr

from app.helpers.helper_service import now_iso


# --- OAuth ---
class OAuthAccountSchemaDb(BaseModel):
    provider: str
    email: EmailStr
    model_config = ConfigDict(from_attributes=True)


# --- Notification Settings ---
class NotificationSettingsSchemaDb(BaseModel):
    email_enabled: bool
    in_app_enabled: bool
    model_config = ConfigDict(from_attributes=True)

class UserDb(BaseModel):
    """Return User db Model"""
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    email: EmailStr
    nickname: str
    password_hash: str
    avatar_url: Optional[str]
    theme_preference: str
    bgg_username: Optional[str]
    is_email_verified: bool
    created_at: datetime
    oauth_accounts: list[OAuthAccountSchemaDb] = []
    notification_settings: Optional[NotificationSettingsSchemaDb] = None
    
    

class NewUserDb(BaseModel):
    """Used to persist a new user in the db"""

    id: uuid.UUID
    email: EmailStr
    password_hash: str
    nickname: str
    avatar_url: Optional[str] = None
    theme_preference: Optional[str] = None
    bgg_username: Optional[str] = None
    is_email_verified: Optional[bool] = None
    notification_settings: Optional[NotificationSettingsSchemaDb]
    oauth_accounts: list[OAuthAccountSchemaDb]
    created_at: datetime = now_iso()


# --- User ---
class UserCreateDb(BaseModel):
    """Used to create a new user with minimum information(input)"""
    
    email: EmailStr
    nickname: str
    password_hash: Optional[str] = None


class UserUpdateDb(BaseModel):
    """Updatable field (all optionals)"""
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    avatar_url: Optional[str] = None
    theme_preference: Optional[str] = None
    bgg_username: Optional[str] = None
    is_email_verified: Optional[bool] = None
