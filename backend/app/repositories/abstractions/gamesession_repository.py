from abc import ABC, abstractmethod
from typing import List, Literal, Optional


class GameSessionsRepository(ABC):

    @abstractmethod
    async def get_by_id(
        self, gamesession_id: str
    ) -> Optional[dict]:  # todo: replace with GameSession
        pass

    @abstractmethod
    async def get_all(
        self, limit: int
    ) -> Optional[List]:  # todo: replace with GameSession
        pass

    @abstractmethod
    async def update(self, gamesession_id: str, update_data: dict):
        pass

    @abstractmethod
    async def create(self, gamesession: dict) -> None:
        pass

    @abstractmethod
    async def update_session_status_response(
        session_id: str, user_id: str, response: Literal["accepted", "declined"]
    ) -> None:
        pass

    @abstractmethod
    async def find_all(
        self, query: dict, limit: int
    ) -> List:  # todo: replace with List of GameSession
        pass

    # todo: change date in proper date format
    @abstractmethod
    async def close_session(
        self, gamesession_id: str, final_date: str, final_game: str
    ) -> None:
        pass

    @abstractmethod
    async def cancel_session(self, gamesession_id: str) -> None:
        pass

    @abstractmethod
    async def remove_session_vote(self, gamesession_id: str, user_id: str) -> None:
        pass

    @abstractmethod
    async def add_session_vote(
        self, gamesession_id: str, user_id: str, option_id: str
    ) -> None:
        pass
