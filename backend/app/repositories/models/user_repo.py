# --- User ---
from datetime import datetime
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
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    nickname: str
    password_hash: str
    avatar_url: str| None
    theme_preference: str
    bgg_username: str| None
    is_email_verified: bool
    created_at: datetime
    oauth_accounts: list[OAuthAccountSchemaDb] = []
    notification_settings: NotificationSettingsSchemaDb| None= None
    
    

class NewUserDb(BaseModel):
    """Used to persist a new user in the db"""

    id: uuid.UUID
    email: EmailStr
    password_hash: str
    nickname: str
    avatar_url: str| None = None
    theme_preference: str| None  = None
    bgg_username: str| None  = None
    is_email_verified: bool| None  = None
    notification_settings: NotificationSettingsSchemaDb| None 
    oauth_accounts: list[OAuthAccountSchemaDb]
    created_at: datetime = now_iso()


# --- User ---
class UserCreateDb(BaseModel):
    """Used to create a new user with minimum information(input)"""
    
    email: EmailStr
    nickname: str
    password_hash: str| None  = None


class UserUpdateDb(BaseModel):
    """Updatable field (all optionals)"""
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    avatar_url: str| None  = None
    theme_preference: str| None  = None
    bgg_username: str| None  = None
    is_email_verified: bool| None  = None
