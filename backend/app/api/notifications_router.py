from typing import List

from fastapi import APIRouter, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user

from app.models.notification import NotificationResponse
from app.dependencies import get_notifications_repository
from app.repositories.abstractions.notifications_repository import (
    NotificationsRepository,
)
from app.models.user import UserResponse


notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])

# ==================== NOTIFICATION ENDPOINTS ====================


@notifications_router.get("/", response_model=List[NotificationResponse])
async def get_notifications(
    unread_only: bool = False,
    current_user: UserResponse = Depends(get_current_user),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    current_user_id = str(current_user.id)
    query = {"user_id": current_user_id}
    if unread_only:
        query["read"] = False
    # todo: check the returns.. if dict or list
    notifications = await notifications_repo.find_all(query, 50)
    return [NotificationResponse(**n) for n in notifications]


@notifications_router.patch("/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    result = await notifications_repo.mark_notification_read(
        notification_id, current_user["id"]
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"message": "Marked as read"}


@notifications_router.patch("/read-all")
async def mark_all_read(
    current_user: dict = Depends(get_current_user),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    await notifications_repo.mark_all_notification_read(current_user["id"])
    return {"message": "All notifications marked as read"}
