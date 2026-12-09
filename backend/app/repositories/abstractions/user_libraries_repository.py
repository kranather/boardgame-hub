from abc import ABC, abstractmethod
from typing import List
import uuid

from app.repositories.models.user_libraries_repo import UserLibraryDb


class UserLibrariesRepository(ABC):
    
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

    @abstractmethod
    async def add_boardgame(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
    ) -> bool:
        pass

    @abstractmethod
    async def remove_boardgame(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID
    ) -> None:
        pass

    @abstractmethod
    async def clear(self, user_id: uuid.UUID) -> int:
        """Remove every game from the user's library, keeping the library.
        Returns how many games were removed (0 if there is no library)."""
        pass

    @abstractmethod
    async def set_visibility(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
    ) -> bool:
        """Set the visibility of a game in the user's library.
        Returns False if the game is not in that library."""
        pass

    @abstractmethod
    async def delete(self, user_id: uuid.UUID) -> None:
        """Delete the user's library (account deletion, F6-06)."""
        pass
