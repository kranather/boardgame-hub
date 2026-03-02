from typing import List, Optional
from fastapi import logger
from app.db import db
from app.repositories.abstractions.notifications_repository import NotificationsRepository
from app.services.helper_service import generate_id, now_iso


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
    
    async def add_new_notification(self, notification: dict) -> None:
        await db.notifications.insert_one(notification)

    async def create_new_notification(
            user_id: str, 
            notification_type: str, 
            title: str, 
            message: str, 
            data: dict = None) -> dict[str, any]:
        notification = {
            "id": generate_id(),
            "user_id": user_id,
            "notification_type": notification_type,
            "title": title,
            "message": message,
            "data": data or {},
            "read": False,
            "created_at": now_iso()
        }
        #todo: replace with Notification Model
        await db.notifications.insert_one(notification)
        #todo: create logger servoice maybe?
        logger.info(f"[MOCK EMAIL] To: {user_id} | Subject: {title} | Body: {message}")
        return notification

    
