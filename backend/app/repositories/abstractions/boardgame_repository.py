from abc import ABC, abstractmethod
from typing import List, Optional


class BoardgamesRepository(ABC):

    @abstractmethod
    async def get_by_id(
        self, boardgame_id: str
    ) -> Optional[dict]:  # todo: replace with BoardGame
        pass

    @abstractmethod
    async def get_by_bgg_id(
        self, bgg_id: str
    ) -> Optional[dict]:  # todo: replace with BoardGame
        pass

    @abstractmethod
    async def get_all(
        self, limit: int
    ) -> Optional[List]:  # todo: replace with BoardGame
        pass

    @abstractmethod
    async def find_all(self, query: dict, limit: int) -> List:
        pass

    @abstractmethod
    async def update(self, boardgame_id: str, update_data: dict):
        pass

    @abstractmethod
    async def create(self, boardgame: dict) -> None:
        pass
