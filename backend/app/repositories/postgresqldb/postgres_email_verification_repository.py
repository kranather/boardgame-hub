from sqlalchemy import delete as sa_delete, select

from app.repositories.postgresqldb.base import PostgresRepository
from app.helpers.helper_service import normalize_email
from app.orm_models.email_verification_token import EmailVerificationTokenTable
from app.repositories.abstractions.email_verification_repository import EmailVerificationRepository
from app.repositories.models.email_verification_repo import EmailVerificationTokenDb


class PostgresEmailVerificationRepository(PostgresRepository, EmailVerificationRepository):

    async def save_token(self, token_data: EmailVerificationTokenDb) -> None:
        email = normalize_email(token_data.email)
        async with self._db() as session:
            # If a token already exists for that email, overwrite it so a user
            # who registers twice always has only one valid token in the DB
            result = await session.execute(
                select(EmailVerificationTokenTable).where(
                    EmailVerificationTokenTable.email == email
                )
            )
            row = result.scalar_one_or_none()

            if row:
                # Update the existing record in place
                row.token = token_data.token
                row.expires_at = token_data.expires_at
            else:
                session.add(
                    EmailVerificationTokenTable(
                        token=token_data.token,
                        email=email,
                        expires_at=token_data.expires_at,
                    )
                )

    async def get_by_token(self, token: str) -> EmailVerificationTokenDb | None:
        async with self._db() as session:
            row = await session.get(EmailVerificationTokenTable, token)
        if not row:
            return None
        return EmailVerificationTokenDb.model_validate(row, from_attributes=True)

    async def delete_token(self, token: str) -> None:
        async with self._db() as session:
            row = await session.get(EmailVerificationTokenTable, token)
            if row:
                await session.delete(row)

    async def delete_by_email(self, email: str) -> None:
        async with self._db() as session:
            await session.execute(
                sa_delete(EmailVerificationTokenTable).where(
                    EmailVerificationTokenTable.email == normalize_email(email)
                )
            )
