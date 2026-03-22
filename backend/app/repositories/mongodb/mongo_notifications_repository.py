# import logging
# from typing import Any, List
# import uuid
# from app.db import db
# from app.repositories.abstractions.notifications_repository import (
#     NotificationsRepository,
# )
# from app.helpers.helper_service import generate_id, now_iso
# from app.repositories.models.notification_repo import NewNotificationDb, NotificationDb, NotificationFilter

# logger = logging.getLogger(__name__)


# class MongoNotificationsRepository(NotificationsRepository):

#     async def find_all(self, filter: NotificationFilter, limit: int) -> List[NotificationDb] | None:
#         query: dict[str, Any] = {"user_id": str(filter.user_id), "read": filter.read}
#         response = (
#             await db.notifications.find(query, {"_id": 0})
#             .sort("created_at", -1)
#             .to_list(limit)
#         )
#         return [NotificationDb.model_validate(item) for item in response]

#     async def mark_notification_read(self, notification_id: uuid.UUID, current_user_id: uuid.UUID):
#         return await db.notifications.update_one(
#             {"id": str(notification_id), "user_id": str(current_user_id)},
#             {"$set": {"read": True}},
#         )

#     async def mark_all_notification_read(self, current_user_id: uuid.UUID):
#         await db.notifications.update_many(
#             {"user_id": str(current_user_id), "read": False}, {"$set": {"read": True}}
#         )

#     # async def add_new_notification(self, notification: dict) -> None:
#     #     await db.notifications.insert_one(notification)

#     async def create_new_notification(
#         self,
#         notification: NewNotificationDb
#     ) -> None:
#         raw_dto = notification.model_dump(mode="json")
#         await db.notifications.insert_one(raw_dto)
        
#         #logger.info(f"[MOCK EMAIL] To: {user_id} | Subject: {title} | Body: {message}")
#         return 
