from pydantic import BaseModel, EmailStr, field_validator

from app.helpers.helper_service import normalize_email
from app.models.common import MessageResponse
from app.models.user import UserResponse


class UserLogin(BaseModel):
    identifier: str  # email or nickname
    password: str


class TokenResponse(BaseModel):
    # None when the session is in the HttpOnly cookie (web, F5-10): the token
    # never reaches JavaScript
    access_token: str | None = None
    token_type: str = "bearer"
    user: UserResponse


class GoogleMobileLoginRequest(BaseModel):
    # id_token: JWT signed by Google returned by the native Capacitor plugin
    # (@codetrix-studio/capacitor-google-auth). The audience (aud) claim must
    # match the Web Client ID (GOOGLE_CLIENT_ID) because the plugin is
    # configured with serverClientId = Web Client ID.
    id_token: str
    # server_auth_code: optional authorization code that the backend
    # exchanges for a Google refresh_token (Calendar offline access).
    # Present when the plugin has forceCodeForRefreshToken=true and the
    # user consented to the requested scopes. If None, login still works
    # (identity only, no offline Google API calls).
    server_auth_code: str | None = None


# Same answer as MessageResponse (app/models/common.py), under its old name
BaseResponse = MessageResponse


class ResendVerificationRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return normalize_email(value)
