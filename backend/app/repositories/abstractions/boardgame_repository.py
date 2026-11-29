from abc import ABC, abstractmethod
from typing import List
import uuid

from app.repositories.models.boardgame_repo import BoardGameDb, BoardGameFilter, BoardGameNameEntry, NewBoardGameDb, UpdateBoardGameDb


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
    async def list_name_entries(self) -> List[BoardGameNameEntry]:
        """Every game's id, name, bgg_id and year (no limit): the input of
        name-based deduplication."""
        pass

    @abstractmethod
    async def find_all(self, filter: BoardGameFilter, limit: int) -> List[BoardGameDb]:
        pass

    @abstractmethod
    async def update(self, boardgame_id: uuid.UUID, update_data: UpdateBoardGameDb):
        pass

    @abstractmethod
    async def create(self, boardgame: NewBoardGameDb) -> uuid.UUID:
        """Insert a boardgame and return the id of the stored row.

        If a game with the same non-null `bgg_id` already exists (e.g. a
        concurrent import won the race), nothing is inserted and the id of
        the existing row is returned instead of `boardgame.id`.
        """
        pass
