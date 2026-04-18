from abc import ABC, abstractmethod
from datetime import datetime
import uuid

from app.repositories.models.oauth_token_repo import OAuthTokenDb


class OAuthTokenRepository(ABC):

    @abstractmethod
    async def upsert(
        self,
        user_id: uuid.UUID,
        provider: str,
        refresh_token: str,
        access_token: str | None = None,
        access_token_exp: datetime | None = None,
    ) -> None:
        """Insert or replace the token row for (user_id, provider).

        Must encrypt refresh_token (and access_token if provided) at rest.
        """
        pass

    @abstractmethod
    async def get(self, user_id: uuid.UUID, provider: str) -> OAuthTokenDb | None:
        """Return the decrypted token bundle, or None if no row exists."""
        pass

    @abstractmethod
    async def delete(self, user_id: uuid.UUID, provider: str) -> None:
        pass
