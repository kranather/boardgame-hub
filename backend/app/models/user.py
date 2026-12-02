import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator
from typing import Literal
from app.helpers.helper_service import normalize_email
from app.models.notification import NotificationSettings
from app.repositories.models.user_repo import OAuthProvider


class OAuthAccountResponse(BaseModel):
    """OAuth account info exposed to the frontend."""
    model_config = ConfigDict(from_attributes=True)

    provider: OAuthProvider
    email: str
    granted_scopes: list[str] = []

# User Models

class UserCreate(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    email: EmailStr
    password: str
    nickname: str

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return normalize_email(value)


class UserUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    avatar_url: str| None = None
    theme_preference: Literal["dark", "light"]| None = None
    notification_settings: NotificationSettings| None = None
    bgg_username: str| None = None
    preferred_color: str| None = None
    preferred_group_id: uuid.UUID | None = None
    google_calendar_name: str| None = None
    google_calendar_integration_enabled: bool| None = None


class PublicUserResponse(BaseModel):
    """Profile of *another* user: only what is needed to render them in a
    group or session. Never add email, tokens or settings here."""
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    nickname: str
    avatar_url: str | None = None
    preferred_color: str | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    email: str
    nickname: str
    avatar_url: str| None = None
    theme_preference: str = "dark"
    notification_settings: NotificationSettings
    bgg_username: str| None = None
    preferred_color: str| None = None
    preferred_group_id: uuid.UUID | None = None
    calendar_token: str| None = None
    google_calendar_id: str| None = None
    google_calendar_name: str = "BoardGameHub - Sessions"
    google_calendar_integration_enabled: bool = False
    oauth_accounts: list[OAuthAccountResponse] = []
