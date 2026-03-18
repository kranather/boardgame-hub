from abc import ABC, abstractmethod
from typing import List
import uuid

from app.repositories.models.boardgame import BoardGameDb, UpdateBoardGameDb


class BoardgamesRepository(ABC):

    @abstractmethod
    async def get_by_id(self, boardgame_id: uuid.UUID) -> BoardGameDb | None:
        pass

    @abstractmethod
    async def get_by_bgg_id(self, bgg_id: str) -> BoardGameDb | None:
        pass

    @abstractmethod
    async def get_all(self, limit: int) -> List[BoardGameDb] | None:
        pass

    @abstractmethod
    async def find_all(self, query: List[uuid.UUID], limit: int) -> List[BoardGameDb]:
        pass

    @abstractmethod
    async def update(self, boardgame_id: uuid.UUID, update_data: UpdateBoardGameDb):
        pass

    @abstractmethod
    async def create(self, boardgame: dict) -> None:
        pass
