from abc import ABC, abstractmethod
from typing import Iterable
import uuid
from app.repositories.models.user_repo import NewUserDb, OAuthAccountSchemaDb, UserDb, UserUpdateDb


class UserRepository(ABC):

    @abstractmethod
    async def get_by_id(self, user_id: uuid.UUID) -> UserDb | None:
        pass

    @abstractmethod
    async def get_by_nickname(self, user_nickname: str) -> UserDb | None:
        pass

    @abstractmethod
    async def get_by_email(self, user_email: str) -> UserDb | None:
        pass
    
    @abstractmethod
    async def set_email_verified(self, user_email: str) -> None:
        pass

    @abstractmethod
    async def update(self, user_id: uuid.UUID, update_data: UserUpdateDb) -> None:
        pass

    @abstractmethod
    async def create(self, user: NewUserDb) -> None:
        pass

    @abstractmethod
    async def upsert_oauth_account(self, user_id: uuid.UUID, account: OAuthAccountSchemaDb) -> None:
        """Add or replace the OAuth account entry for the given provider.
        If an entry with account.provider already exists it is replaced
        (so granted_scopes are always up-to-date); otherwise it is appended.
        """
        pass

    @abstractmethod
    async def get_by_calendar_token(self, token: str) -> UserDb | None:
        pass

    @abstractmethod
    async def set_calendar_token(self, user_id: uuid.UUID, token: str) -> None:
        pass

    @abstractmethod
    async def delete(self, user_id: uuid.UUID) -> None:
        """Delete the user row (account deletion, F6-06)."""
        pass

    @abstractmethod
    async def get_by_ids(self, user_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, UserDb]:
        """The users with these ids, in one query, keyed by id. Ids that do not
        exist are missing from the result (F4-08)."""
        pass

    @abstractmethod
    async def increment_token_version(self, user_id: uuid.UUID) -> None:
        """Invalidate every token of the user issued so far (F5-10)."""
        pass
