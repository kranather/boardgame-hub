from abc import ABC, abstractmethod
from typing import List
import uuid
from app.repositories.models.notification_repo import (
    InviteResponse,
    NewNotificationDb,
    NotificationDb,
    NotificationFilter,
)


class NotificationsRepository(ABC):

    @abstractmethod
    async def get_by_id(
        self, notification_id: uuid.UUID, user_id: uuid.UUID
    ) -> NotificationDb | None:
        """Return the notification only if it belongs to `user_id`."""
        pass

    @abstractmethod
    async def record_invite_response(
        self, notification_id: uuid.UUID, user_id: uuid.UUID, response: InviteResponse
    ) -> bool:
        """Atomically record the answer to a GROUP_INVITE notification owned by
        `user_id` and mark it read. Returns False if the notification does not
        exist, is not a group invite, or was already answered."""
        pass

    @abstractmethod
    async def find_all(self, filter: NotificationFilter, limit: int) -> List[NotificationDb] | None:
        pass

    @abstractmethod
    async def mark_notification_read(
        self, notification_id: uuid.UUID, current_user_id: uuid.UUID
    ) -> bool:
        """Mark a notification owned by `current_user_id` as read.
        Returns False when no such notification exists for that user."""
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

    @abstractmethod
    async def delete_for_user(self, user_id: uuid.UUID) -> None:
        """Delete the notifications received by `user_id` and those, received
        by others, that were caused by them (group invites sent by them):
        account deletion, F6-06."""
        pass
