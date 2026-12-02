from datetime import datetime, timezone
import logging
import uuid

from cryptography.fernet import InvalidToken
from sqlalchemy import delete

from app.repositories.postgresqldb.base import PostgresRepository
from app.helpers.token_crypto import decrypt_token, encrypt_token
from app.orm_models.oauth_token import OAuthTokenTable
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.models.oauth_token_repo import OAuthTokenDb

logger = logging.getLogger(__name__)


class PostgresOAuthTokenRepository(PostgresRepository, OAuthTokenRepository):

    async def upsert(
        self,
        user_id: uuid.UUID,
        provider: str,
        refresh_token: str,
        access_token: str | None = None,
        access_token_exp: datetime | None = None,
    ) -> None:
        async with self._db() as session:
            row = await session.get(OAuthTokenTable, (user_id, provider))

            refresh_enc = encrypt_token(refresh_token)
            access_enc = encrypt_token(access_token) if access_token else None
            now = datetime.now(timezone.utc)

            if row is None:
                row = OAuthTokenTable(
                    user_id=user_id,
                    provider=provider,
                    refresh_token_enc=refresh_enc,
                    access_token_enc=access_enc,
                    access_token_exp=access_token_exp,
                    updated_at=now,
                )
                session.add(row)
            else:
                row.refresh_token_enc = refresh_enc
                row.access_token_enc = access_enc
                row.access_token_exp = access_token_exp
                row.updated_at = now

    async def get(self, user_id: uuid.UUID, provider: str) -> OAuthTokenDb | None:
        async with self._db() as session:
            row = await session.get(OAuthTokenTable, (user_id, provider))
            if row is None:
                return None
            try:
                return OAuthTokenDb(
                    user_id=row.user_id,
                    provider=row.provider,
                    refresh_token=decrypt_token(row.refresh_token_enc),
                    access_token=decrypt_token(row.access_token_enc) if row.access_token_enc else None,
                    access_token_exp=row.access_token_exp,
                    updated_at=row.updated_at,
                )
            except InvalidToken:
                # Encrypted with another key (a restored database, a rotated
                # key): as good as no token. The caller treats it like a user
                # who never connected Google, and the user can connect again.
                # A missing key is a different matter: that stays an error.
                logger.warning(
                    "Stored %(Provider)s token of user %(TargetUserId)s cannot be decrypted",
                    {"Provider": row.provider, "TargetUserId": str(row.user_id)},
                )
                return None

    async def delete(self, user_id: uuid.UUID, provider: str) -> None:
        async with self._db() as session:
            await session.execute(
                delete(OAuthTokenTable).where(
                    OAuthTokenTable.user_id == user_id,
                    OAuthTokenTable.provider == provider,
                )
            )
