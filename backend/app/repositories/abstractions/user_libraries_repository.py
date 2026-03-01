from abc import ABC, abstractmethod
from typing import Optional

class UserLibrariesRepository(ABC):
    
    @abstractmethod
    async def create(self, user_id: str,  games: dict) -> Optional[dict]:
        pass

    @abstractmethod
    async def get_by_user_id(self, user_id: str) -> Optional[dict]:
        pass

    #todo: temporary, replace maybe with corret Model
    @abstractmethod
    async def add_boardgame(self, user_id: str, boardgame_id: str, is_visible: bool = True) -> None:
        pass

    #todo: remove_boardgame()