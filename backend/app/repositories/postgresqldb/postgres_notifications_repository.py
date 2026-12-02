import logging
import uuid
from typing import List

from sqlalchemy import cast, delete as sa_delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import JSONB

from app.repositories.postgresqldb.base import PostgresRepository
from app.orm_models.notification import NotificationTable
from app.repositories.abstractions.notifications_repository import NotificationsRepository
from app.repositories.models.notification_repo import (
    InviteResponse,
    NewNotificationDb,
    NotificationDb,
    NotificationFilter,
    NotificationType,
)

logger = logging.getLogger(__name__)


def _orm_to_pydantic(row: NotificationTable) -> NotificationDb:
    """Convert a SQLAlchemy ORM row to the Pydantic NotificationDb model."""
    return NotificationDb.model_validate(row, from_attributes=True)


class PostgresNotificationsRepository(PostgresRepository, NotificationsRepository):

    async def get_by_id(
        self, notification_id: uuid.UUID, user_id: uuid.UUID
    ) -> NotificationDb | None:
        async with self._db() as session:
            result = await session.execute(
                select(NotificationTable)
                .where(NotificationTable.id == notification_id)
                .where(NotificationTable.user_id == user_id)
            )
            row = result.scalar_one_or_none()
        return _orm_to_pydantic(row) if row else None

    async def record_invite_response(
        self, notification_id: uuid.UUID, user_id: uuid.UUID, response: InviteResponse
    ) -> bool:
        # Single conditional UPDATE: the "not yet answered" check and the write
        # happen atomically, so a double submit cannot consume an invite twice.
        current_data = func.coalesce(NotificationTable.data, cast({}, JSONB))
        async with self._db() as session:
            result = await session.execute(
                update(NotificationTable)
                .where(NotificationTable.id == notification_id)
                .where(NotificationTable.user_id == user_id)
                .where(NotificationTable.notification_type == NotificationType.GROUP_INVITE)
                # ->> returns NULL both when the key is missing (older rows)
                # and when it is JSON null (rows serialized with the field).
                .where(current_data["invite_response"].astext.is_(None))
                .values(
                    read=True,
                    data=current_data.op("||")(
                        func.jsonb_build_object("invite_response", response)
                    ),
                )
                .returning(NotificationTable.id)
            )
            return result.scalar_one_or_none() is not None

    async def find_all(self, filter: NotificationFilter, limit: int) -> List[NotificationDb]:
        async with self._db() as session:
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
    ) -> bool:
        # Single targeted UPDATE — no need to fetch the row first. RETURNING
        # tells us whether a row owned by the user matched.
        async with self._db() as session:
            result = await session.execute(
                update(NotificationTable)
                .where(NotificationTable.id == notification_id)
                .where(NotificationTable.user_id == current_user_id)
                .values(read=True)
                .returning(NotificationTable.id)
            )
            return result.scalar_one_or_none() is not None

    async def mark_all_notification_read(self, current_user_id: uuid.UUID) -> None:
        # Bulk UPDATE — mirrors Mongo's update_many
        async with self._db() as session:
            await session.execute(
                update(NotificationTable)
                .where(NotificationTable.user_id == current_user_id)
                .where(NotificationTable.read == False)  # noqa: E712
                .values(read=True)
            )

    async def create_new_notification(self, notification: NewNotificationDb) -> None:
        async with self._db() as session:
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

    async def delete_for_user(self, user_id: uuid.UUID) -> None:
        user_id_str = str(user_id)
        async with self._db() as session:
            await session.execute(
                sa_delete(NotificationTable).where(
                    or_(
                        NotificationTable.user_id == user_id,
                        NotificationTable.data["invited_by_user_id"].astext == user_id_str,
                    )
                )
            )
