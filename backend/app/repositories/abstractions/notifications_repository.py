from abc import ABC, abstractmethod
from typing import List, Optional


class NotificationsRepository(ABC):

    @abstractmethod
    async def find_all(self,query : dict, limit: int) -> Optional[List]:
        pass

    @abstractmethod
    async def mark_notification_read(self, notification_id: str,current_user_id: str):
        pass

    @abstractmethod
    async def mark_all_notification_read(self, current_user_id: str):
        pass
