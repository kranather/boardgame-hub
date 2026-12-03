# --- User ---
from datetime import datetime
from enum import Enum
import uuid
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.helpers.helper_service import now_iso


# --- OAuth ---

class OAuthProvider(str, Enum):
    GOOGLE = "google"


class OAuthAccountSchemaDb(BaseModel):
    """OAuth account linked to a user.

    Fields:
    - provider:       which OAuth provider (e.g. google)
    - email:          the email address returned by the provider
    - granted_scopes: OAuth scopes the user explicitly granted at login time.
                      Used by the app to know what it is allowed to do on
                      the user's behalf (e.g. write to Google Calendar).
    """
    model_config = ConfigDict(from_attributes=True)

    provider: OAuthProvider
    email: EmailStr
    granted_scopes: list[str] = []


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
    preferred_color: str| None = None
    preferred_group_id: uuid.UUID | None = None
    calendar_token: str| None = None
    google_calendar_id: str| None = None
    google_calendar_name: str = "BoardGameHub - Sessions"
    google_calendar_integration_enabled: bool = False
    is_email_verified: bool
    created_at: datetime
    token_version: int = 0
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
    preferred_color: str| None  = None
    preferred_group_id: uuid.UUID | None  = None
    is_email_verified: bool| None  = None
    notification_settings: NotificationSettingsSchemaDb| None
    oauth_accounts: list[OAuthAccountSchemaDb]
    created_at: datetime = Field(default_factory=now_iso)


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
    preferred_color: str| None  = None
    preferred_group_id: uuid.UUID | None  = None
    is_email_verified: bool| None  = None
    google_calendar_id: str| None  = None
    google_calendar_name: str| None  = None
    google_calendar_integration_enabled: bool| None  = None
