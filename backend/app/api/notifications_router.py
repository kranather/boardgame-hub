from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from app.services.helper_user_service import get_current_user

from app.db import db
from app.models.notification import NotificationResponse


notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])


# ==================== NOTIFICATION ENDPOINTS ====================

@notifications_router.get("/", response_model=List[NotificationResponse])
async def get_notifications(unread_only: bool = False, current_user: dict = Depends(get_current_user)):
    query = {"user_id": current_user["id"]}
    if unread_only:
        query["read"] = False
    notifications = await db.notifications.find(query, {"_id": 0}).sort("created_at", -1).to_list(50)
    return [NotificationResponse(**n) for n in notifications]

@notifications_router.patch("/{notification_id}/read")
async def mark_notification_read(notification_id: str, current_user: dict = Depends(get_current_user)):
    result = await db.notifications.update_one(
        {"id": notification_id, "user_id": current_user["id"]},
        {"$set": {"read": True}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"message": "Marked as read"}

@notifications_router.patch("/read-all")
async def mark_all_read(current_user: dict = Depends(get_current_user)):
    await db.notifications.update_many(
        {"user_id": current_user["id"], "read": False},
        {"$set": {"read": True}}
    )
    return {"message": "All notifications marked as read"}
