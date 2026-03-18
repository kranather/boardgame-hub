from abc import ABC, abstractmethod
from typing import List
import uuid
from app.repositories.models.notification_repo import NewNotificationDb, NotificationDb, NotificationFilter


class NotificationsRepository(ABC):

    @abstractmethod
    async def find_all(self, filter: NotificationFilter, limit: int) -> List[NotificationDb] | None:
        pass

    @abstractmethod
    async def mark_notification_read(
        self, notification_id: uuid.UUID, current_user_id: uuid.UUID
    ):
        pass

    @abstractmethod
    async def mark_all_notification_read(self, current_user_id: uuid.UUID):
        pass

    # @abstractmethod
    # async def add_new_notification(self, notification: dict) -> None:
    #     pass

    @abstractmethod
    async def create_new_notification(self, notification: NewNotificationDb) -> None:
        pass
