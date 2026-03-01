from abc import ABC, abstractmethod
from typing import Optional

class PlaygroupRepository(ABC):

    @abstractmethod
    async def get_by_id(self, playgroup_id: str) -> Optional[dict]:
        pass

    # @abstractmethod
    # async def update(self, user_id:str, update_data: dict) -> None:
    #     pass

    # @abstractmethod
    # async def create(self, user: dict) -> None:
    #     pass