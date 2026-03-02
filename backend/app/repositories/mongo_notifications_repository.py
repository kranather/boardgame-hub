from typing import List, Optional

from app.db import db
from app.repositories.abstractions.notifications_repository import NotificationsRepository


class MongoNotificationsRepository(NotificationsRepository):

    async def find_all(self, query : dict, limit: int) -> Optional[List]:
        return await db.notifications.find(query, {"_id": 0}).sort("created_at", -1).to_list(limit)
    
    async def mark_notification_read(self, notification_id: str,current_user_id: str):
        return await db.notifications.update_one(
                                            {"id": notification_id, "user_id": current_user_id},
                                            {"$set": {"read": True}}
                                        )

    async def mark_all_notification_read(self, current_user_id: str):
        await db.notifications.update_many(
                                    {"user_id": current_user_id, "read": False},
                                    {"$set": {"read": True}}
                                )

    
