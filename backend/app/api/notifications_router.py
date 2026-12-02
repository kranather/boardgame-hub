from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from app.models.common import MessageResponse
from app.helpers.helper_user_service import get_current_user

from app.models.notification import NotificationResponse
from app.dependencies import get_notifications_repository
from app.repositories.abstractions.notifications_repository import (
    NotificationsRepository,
)
from app.models.user import UserResponse
from app.repositories.models.notification_repo import NotificationFilter


notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])

# ==================== NOTIFICATION ENDPOINTS ====================

@notifications_router.get("/", response_model=List[NotificationResponse])
async def get_notifications(
    unread_only: bool = False,
    limit: int = Query(50, ge=1, le=200),
    current_user: UserResponse = Depends(get_current_user),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    current_user_id = current_user.id
    filter = NotificationFilter(
        user_id=current_user_id,
        read=False if unread_only else None
    )

    notifications = await notifications_repo.find_all(filter, limit)
    if (notifications is None):
        return []
    return [NotificationResponse.model_validate(item) for item in notifications]


@notifications_router.patch("/{notification_id}/read", response_model=MessageResponse)
async def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    # The repository returned None while the router read `.matched_count`
    # (a MongoDB leftover), so this endpoint always failed with a 500.
    updated = await notifications_repo.mark_notification_read(
        notification_id, current_user.id
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Notification not found")
    #todo: create a model for response
    return {"message": "Marked as read"}


@notifications_router.patch("/read-all", response_model=MessageResponse)
async def mark_all_read(
    current_user: UserResponse = Depends(get_current_user),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    current_user_id = current_user.id
    await notifications_repo.mark_all_notification_read(current_user_id)
    #todo: create a model for response
    return {"message": "All notifications marked as read"}
