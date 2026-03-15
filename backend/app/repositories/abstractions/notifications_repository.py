from abc import ABC, abstractmethod
from typing import Any, List
import uuid


class NotificationsRepository(ABC):

    @abstractmethod
    async def find_all(self, query: dict, limit: int) -> List | None:
        pass

    @abstractmethod
    async def mark_notification_read(self, notification_id: str, current_user_id: str):
        pass

    @abstractmethod
    async def mark_all_notification_read(self, current_user_id: str):
        pass

    @abstractmethod
    async def add_new_notification(self, notification: dict) -> None:
        pass

    @abstractmethod
    async def create_new_notification(
        self,
        user_id: uuid.UUID,
        notification_type: str,
        title: str,
        message: str,
        data: dict | None = None,
    ) -> dict[str, Any]:
        pass
