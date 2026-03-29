import re
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator
from typing import Literal, Optional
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
    
    # @field_validator("password")
    # @classmethod
    # def validate_password(cls, v: str) -> str:
    #     if len(v) < 12:
    #         raise ValueError("Password must be at least 12 characters long")
    #     if len(v) > 60:
    #         raise ValueError("Password must not exceed 60 characters")
    #     return v


class UserUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    avatar_url: Optional[str] = None
    theme_preference: Optional[Literal["dark", "light"]] = None
    notification_settings: Optional[NotificationSettings] = None
    bgg_username: Optional[str] = None
    preferred_color: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    email: str
    nickname: str
    avatar_url: Optional[str] = None
    theme_preference: str = "dark"
    notification_settings: NotificationSettings
    bgg_username: Optional[str] = None
    preferred_color: Optional[str] = None
    oauth_accounts: list[OAuthAccountResponse] = []
