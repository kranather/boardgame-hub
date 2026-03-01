from fastapi import APIRouter, Depends, HTTPException
from app.models.user import UserResponse, UserUpdate
from app.services.helper_user_service import get_current_user

from app.dependencies import get_user_repository
from app.repositories.abstractions.user_repository import UserRepository;

users_router = APIRouter(prefix="/users", tags=["users"])

@users_router.patch("/me", response_model=UserResponse)
async def update_user(
        update_data: UserUpdate, 
        current_user: dict = Depends(get_current_user),
        users_repo: UserRepository = Depends(get_user_repository)
    ):

    update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}

    if update_dict.get("notification_settings"):
        update_dict["notification_settings"] = update_data.notification_settings.model_dump()
    
    #todo: check if current_user["id"] is null
    if update_dict:
        await users_repo.update(user_id= current_user["id"], update_data= update_dict)
    
    updated_user = await users_repo.get_by_id(current_user["id"])

    return UserResponse(**updated_user)

@users_router.get("/{user_id}", response_model=UserResponse)
async def get_user(
        user_id: str,
        current_user: dict = Depends(get_current_user),
        users_repo: UserRepository = Depends(get_user_repository)
    ):
    user = await users_repo.get_by_id(user_id)

    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return UserResponse(**user)