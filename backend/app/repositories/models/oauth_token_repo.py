from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict


class OAuthTokenDb(BaseModel):
    """Decrypted OAuth token bundle for (user, provider)."""
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    provider: str
    refresh_token: str
    access_token: str | None = None
    access_token_exp: datetime | None = None
    updated_at: datetime | None = None
