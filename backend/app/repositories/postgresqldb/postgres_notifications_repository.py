import logging
import uuid
from typing import List

from sqlalchemy import select, update

from app.db import get_db_session
from app.orm_models.notification import NotificationTable
from app.repositories.abstractions.notifications_repository import NotificationsRepository
from app.repositories.models.notification_repo import (
    NewNotificationDb,
    NotificationDb,
    NotificationFilter,
)

logger = logging.getLogger(__name__)


def _orm_to_pydantic(row: NotificationTable) -> NotificationDb:
    """Convert a SQLAlchemy ORM row to the Pydantic NotificationDb model."""
    return NotificationDb.model_validate(row, from_attributes=True)


class PostgresNotificationsRepository(NotificationsRepository):

    async def find_all(self, filter: NotificationFilter, limit: int) -> List[NotificationDb]:
        async with get_db_session() as session:
            query = (
                select(NotificationTable)
                .where(NotificationTable.user_id == filter.user_id)
                .order_by(NotificationTable.created_at.desc())
                .limit(limit)
            )
            if filter.read is not None:
                query = query.where(NotificationTable.read == filter.read)
            result = await session.execute(query)
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    async def mark_notification_read(
        self,
        notification_id: uuid.UUID,
        current_user_id: uuid.UUID,
    ) -> None:
        # Single targeted UPDATE — no need to fetch the row first
        async with get_db_session() as session:
            await session.execute(
                update(NotificationTable)
                .where(NotificationTable.id == notification_id)
                .where(NotificationTable.user_id == current_user_id)
                .values(read=True)
            )

    async def mark_all_notification_read(self, current_user_id: uuid.UUID) -> None:
        # Bulk UPDATE — mirrors Mongo's update_many
        async with get_db_session() as session:
            await session.execute(
                update(NotificationTable)
                .where(NotificationTable.user_id == current_user_id)
                .where(NotificationTable.read == False)  # noqa: E712
                .values(read=True)
            )

    async def create_new_notification(self, notification: NewNotificationDb) -> None:
        async with get_db_session() as session:
            row = NotificationTable(
                id=notification.id,
                user_id=notification.user_id,
                notification_type=notification.notification_type,
                title=notification.title,
                message=notification.message,
                read=notification.read,
                created_at=notification.created_at,
                data=(
                    notification.data.model_dump(mode="json")
                    if notification.data else None
                ),
            )
            session.add(row)