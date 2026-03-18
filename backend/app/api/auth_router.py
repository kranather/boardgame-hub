from fastapi import APIRouter, Depends, HTTPException
from app.dependencies import get_user_libraries_repository, get_user_repository
from app.models.auth import TokenResponse, UserLogin
from app.models.user import UserCreate, UserResponse
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.user_libraries_repo import UserLibraryDb
from app.repositories.models.user_repo import NewUserDb, NotificationSettingsSchemaDb
from app.helpers.helper_service import create_token, generate_uuid, hash_password, now_iso, verify_password
from app.helpers.helper_user_service import get_current_user


auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.post("/register", response_model=TokenResponse)
async def register(
    user_data: UserCreate,
    users_repo: UserRepository = Depends(get_user_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    # Check if email already exists
    existing = await users_repo.get_by_email(user_email=user_data.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    # todo: change error message

    # Check if nickname already exists
    existing_nickname = await users_repo.get_by_nickname(user_data.nickname)
    if existing_nickname:
        raise HTTPException(status_code=400, detail="Nickname already taken")

    # Create the new user
    user_id = generate_uuid()

    user = NewUserDb(
        id=user_id,
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        nickname=user_data.nickname,
        avatar_url=None,
        theme_preference="dark",
        bgg_username=None,
        created_at=now_iso(),
        is_email_verified=False,
        notification_settings=NotificationSettingsSchemaDb(
            email_enabled=False,
            in_app_enabled=True
        ),
        oauth_accounts=[],
    )
    
    await users_repo.create(user)

    user_library = UserLibraryDb(
        user_id=user_id,
        games=[]
    )
    # Create user library
    await user_libraries_repo.create(user_library)

    #todo: remove token from here. User need to verify auth via email
    #todo: send notification via mail
    user_response = UserResponse.model_validate(user.model_dump(mode="json"))
    token = create_token(user_response.id, user_data.email)
    
    return TokenResponse(access_token=token, user=user_response)


@auth_router.post("/login", response_model=TokenResponse)
async def login(
    credentials: UserLogin, users_repo: UserRepository = Depends(get_user_repository)
):
    user_dto = await users_repo.get_by_email(user_email=credentials.email)

    if not user_dto or not user_dto.is_email_verified:
        raise HTTPException(status_code=401, detail="User not valid")
    
    if not user_dto or not verify_password(
        credentials.password, user_dto.password_hash
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_token(str(user_dto.id), user_dto.email)

    return TokenResponse(access_token=token, user=UserResponse(**user_dto.model_dump(mode="json")))


@auth_router.get("/me", response_model=UserResponse)
async def get_me(current_user: UserResponse = Depends(get_current_user)):
    return UserResponse(**current_user.model_dump())
