from fastapi import APIRouter, Depends, HTTPException
from app.models.user import UserResponse, UserUpdate
from app.services.helper_user_service import get_current_user

from app.db import db;

users_router = APIRouter(prefix="/users", tags=["users"])

@users_router.patch("/me", response_model=UserResponse)
async def update_user(update_data: UserUpdate, current_user: dict = Depends(get_current_user)):
    update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}
    if update_dict.get("notification_settings"):
        update_dict["notification_settings"] = update_data.notification_settings.model_dump()
    
    if update_dict:
        await db.users.update_one({"id": current_user["id"]}, {"$set": update_dict})
    
    updated_user = await db.users.find_one({"id": current_user["id"]}, {"_id": 0, "password_hash": 0})
    return UserResponse(**updated_user)

@users_router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: str, current_user: dict = Depends(get_current_user)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0, "password_hash": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(**user)