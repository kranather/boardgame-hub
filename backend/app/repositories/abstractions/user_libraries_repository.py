from abc import ABC, abstractmethod
from typing import Optional

class UserLibrariesRepository(ABC):
    
    @abstractmethod
    async def create(self, user_id: str,  games: dict) -> Optional[dict]:
        pass