from typing import Iterable
import uuid

from sqlalchemy import delete as sa_delete, func, select, update as sa_update

from app.repositories.postgresqldb.base import PostgresRepository
from app.helpers.helper_service import normalize_email
from app.orm_models.user import UserTable
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.user_repo import NewUserDb, OAuthAccountSchemaDb, UserDb, UserUpdateDb


def _orm_to_pydantic(row: UserTable) -> UserDb:
    """Convert a SQLAlchemy ORM row to the Pydantic UserDb model."""
    return UserDb.model_validate(row, from_attributes=True)


class PostgresUserRepository(PostgresRepository, UserRepository):

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, user_id: uuid.UUID) -> UserDb | None:
        async with self._db() as session:
            row = await session.get(UserTable, user_id)
        return _orm_to_pydantic(row) if row else None

    async def get_by_ids(self, user_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, UserDb]:
        ids = set(user_ids)
        if not ids:
            return {}
        async with self._db() as session:
            result = await session.execute(select(UserTable).where(UserTable.id.in_(ids)))
            rows = result.scalars().all()
        return {row.id: _orm_to_pydantic(row) for row in rows}

    async def get_by_email(self, user_email: str) -> UserDb | None:
        async with self._db() as session:
            result = await session.execute(
                select(UserTable).where(func.lower(UserTable.email) == normalize_email(user_email))
            )
            row = result.scalar_one_or_none()
        return _orm_to_pydantic(row) if row else None

    async def get_by_nickname(self, user_nickname: str) -> UserDb | None:
        # Case-insensitive lookup: nicknames are unique by lower() at the DB
        # level (see ix_users_nickname_lower), so matching with lower() keeps
        # the app behaviour aligned with the uniqueness constraint and lets
        # users log in with any case variant of their nickname.
        async with self._db() as session:
            result = await session.execute(
                select(UserTable).where(
                    func.lower(UserTable.nickname) == user_nickname.lower()
                )
            )
            row = result.scalar_one_or_none()
        return _orm_to_pydantic(row) if row else None

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def create(self, user: NewUserDb) -> None:
        async with self._db() as session:
            row = UserTable(
                id=user.id,
                email=normalize_email(user.email),
                nickname=user.nickname,
                password_hash=user.password_hash,
                avatar_url=user.avatar_url,
                theme_preference=user.theme_preference or "light",
                bgg_username=user.bgg_username,
                is_email_verified=user.is_email_verified or False,
                created_at=user.created_at,
                oauth_accounts=[a.model_dump(mode="json") for a in user.oauth_accounts],
                notification_settings=(
                    user.notification_settings.model_dump(mode="json")
                    if user.notification_settings else None
                ),
            )
            session.add(row)

    async def update(self, user_id: uuid.UUID, update_data: UserUpdateDb) -> None:
        async with self._db() as session:
            row = await session.get(UserTable, user_id)
            if not row:
                return

            # Only update fields that were explicitly set — mirrors exclude_unset
            # behaviour from the original Mongo implementation
            data = update_data.model_dump(mode="json", exclude_unset=True)

            # mode="json" turned the group id into text; the column is a uuid
            if data.get("preferred_group_id"):
                data["preferred_group_id"] = uuid.UUID(data["preferred_group_id"])

            for field, value in data.items():
                setattr(row, field, value)

    async def increment_token_version(self, user_id: uuid.UUID) -> None:
        async with self._db() as session:
            await session.execute(
                sa_update(UserTable)
                .where(UserTable.id == user_id)
                .values(token_version=UserTable.token_version + 1)
            )

    async def upsert_oauth_account(self, user_id: uuid.UUID, account: OAuthAccountSchemaDb) -> None:
        async with self._db() as session:
            row = await session.get(UserTable, user_id)
            if not row:
                return
            # Build new list: replace existing entry for same provider, or append
            current = [a for a in (row.oauth_accounts or []) if a.get("provider") != account.provider.value]
            current.append(account.model_dump(mode="json"))
            # Full reassignment required so SQLAlchemy detects the JSONB mutation
            row.oauth_accounts = current

    async def set_email_verified(self, user_email: str) -> None:
        async with self._db() as session:
            result = await session.execute(
                select(UserTable).where(func.lower(UserTable.email) == normalize_email(user_email))
            )
            row = result.scalar_one_or_none()
            if not row:
                raise ValueError(f"No user found with email: {user_email}")
            row.is_email_verified = True

    async def get_by_calendar_token(self, token: str) -> UserDb | None:
        async with self._db() as session:
            result = await session.execute(
                select(UserTable).where(UserTable.calendar_token == token)
            )
            row = result.scalar_one_or_none()
        return _orm_to_pydantic(row) if row else None

    async def set_calendar_token(self, user_id: uuid.UUID, token: str) -> None:
        async with self._db() as session:
            row = await session.get(UserTable, user_id)
            if not row:
                raise ValueError(f"User {user_id} not found")
            row.calendar_token = token

    async def delete(self, user_id: uuid.UUID) -> None:
        async with self._db() as session:
            await session.execute(sa_delete(UserTable).where(UserTable.id == user_id))
