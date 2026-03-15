from abc import ABC, abstractmethod
from typing import List
import uuid

from app.repositories.models.user_libraries import UserLibraryDb, UserLibraryGameDb


class UserLibrariesRepository(ABC):

    # @abstractmethod
    # async def create(
    #     self, user_id: uuid.UUID, games: list[UserLibraryGameDb]
    # ) -> None:
    #     pass

    @abstractmethod
    async def create(self, user_library: UserLibraryDb) -> None:
        pass

    @abstractmethod
    async def get_by_user_id(self, user_id: uuid.UUID) -> UserLibraryDb | None:
        pass

    @abstractmethod
    async def get_by_user_ids(
        self, user_ids: list[uuid.UUID], limit: int
    ) -> List[UserLibraryDb] | None:
        pass

    # todo: temporary, replace maybe with corret Model
    @abstractmethod
    async def add_boardgame(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
    ) -> None:
        pass

    @abstractmethod
    async def add_boardgame2(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
    ) -> None:
        pass

    @abstractmethod
    async def remove_boardgame(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID
    ) -> None:
        pass

    @abstractmethod
    async def remove_boardgame2(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID
    ) -> None:
        pass

    @abstractmethod
    async def set_visibility(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
    ) -> None:
        pass

    @abstractmethod
    async def set_visibility2(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
    ) -> None:
        pass
