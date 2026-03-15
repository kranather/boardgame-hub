from abc import ABC, abstractmethod
import uuid
from app.repositories.models.user import NewUserDb, UserDb, UserUpdateDb
from app.models.user import UserResponse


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
    async def update(self, user_id: uuid.UUID, update_data: UserUpdateDb) -> None:
        pass

    @abstractmethod
    async def create(self, user: NewUserDb) -> None:
        pass
