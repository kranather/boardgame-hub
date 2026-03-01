from fastapi import APIRouter, Depends, HTTPException
from app.models.user import UserCreate, UserResponse
from app.models.auth import TokenResponse, UserLogin
from app.services.helper_user_service import get_current_user
from app.services.helper_service import generate_id, hash_password, now_iso, verify_password, create_token
from app.dependencies import get_user_libraries_repository, get_user_repository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository

auth_router = APIRouter(prefix="/auth", tags=["auth"])

@auth_router.post("/register", response_model=TokenResponse)
async def register(
        user_data: UserCreate,
        users_repo: UserRepository = Depends(get_user_repository),
        user_libraries_repo: UserLibrariesRepository = Depends(get_user_libraries_repository)
    ):
    # Check if email already exists
    existing = await users_repo.get_by_email(user_email= user_data.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    #todo: change error message
    
    # Check if nickname already exists
    existing_nickname = await users_repo.get_by_nickname(user_data.nickname)
    
    if existing_nickname:
        raise HTTPException(status_code=400, detail="Nickname already taken")
    
    user_id = generate_id()
    user = {
        "id": user_id,
        "email": user_data.email,
        "password_hash": hash_password(user_data.password),
        "nickname": user_data.nickname,
        "display_name": user_data.display_name or user_data.nickname,
        "avatar_url": None,
        "theme_preference": "dark",
        "notification_settings": {"email_enabled": False, "in_app_enabled": True},
        "bgg_username": None,
        "oauth_accounts": [],
        "created_at": now_iso(),
        "is_email_verified": False
    }
    await users_repo.create(user)

    # Create user library
    #await db.user_libraries.insert_one({"user_id": user_id, "games": []})
    await user_libraries_repo.create(user_id = user_id, games = [])
    
    token = create_token(user_id, user_data.email)
    user_response = {k: v for k, v in user.items() if k != "password_hash"}
    return TokenResponse(access_token=token, user=UserResponse(**user_response))

@auth_router.post("/login", response_model=TokenResponse)
async def login(
        credentials: UserLogin,
        users_repo: UserRepository = Depends(get_user_repository)
        ):
    #user = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    user = await users_repo.get_by_email(user_email=credentials.email)

    if not user or not verify_password(credentials.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_token(user["id"], user["email"])
    user_response = {k: v for k, v in user.items() if k != "password_hash"}
    return TokenResponse(access_token=token, user=UserResponse(**user_response))

@auth_router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(**current_user)