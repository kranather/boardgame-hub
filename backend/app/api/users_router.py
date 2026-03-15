import uuid

from fastapi import APIRouter, Depends, HTTPException
from app.models.user import UserResponse, UserUpdateRequest

from app.dependencies import get_user_repository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.user import UserUpdateDb
from helper_user_service import get_current_user

users_router = APIRouter(prefix="/users", tags=["users"])


@users_router.patch("/me", response_model=UserResponse)
async def update_user(
    update_data: UserUpdateRequest,
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
):

    current_user_id = uuid.UUID(current_user.id)

    user_update_db = UserUpdateDb.model_validate(update_data.model_dump())
    if update_data:
        await users_repo.update(user_id=current_user_id, update_data=user_update_db)

    updated_user = await users_repo.get_by_id(current_user_id)
    if updated_user == None:
        raise HTTPException(404, "User not found")

    response = UserResponse.model_validate(updated_user.model_dump())
    return response


@users_router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
):
    user = await users_repo.get_by_id(uuid.UUID(user_id))

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return current_user
