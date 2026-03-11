from abc import ABC, abstractmethod
from typing import Optional
from app.repositories.models.user import NewUserDTO


class UserRepository(ABC):

    @abstractmethod
    async def get_by_id(self, user_id: str) -> Optional[dict]:
        pass

    @abstractmethod
    async def get_by_nickname(self, user_nickname: str) -> Optional[dict]:
        pass
    
    @abstractmethod
    async def get_by_email(self, user_email: str) -> Optional[dict]:
        pass

    @abstractmethod
    async def update(self, user_id:str, update_data: dict) -> None:
        pass

    @abstractmethod
    async def create(self, user: NewUserDTO) -> None:
        pass


