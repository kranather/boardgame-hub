from datetime import datetime, timedelta, timezone
import logging
import secrets
import time
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from app.helpers import rate_limit
from app.helpers.helper_user_service import clear_auth_cookie, set_auth_cookie, wants_cookie
from app.dependencies import (
    get_email_services,
    get_email_verification_repository,
    get_user_libraries_repository,
    get_user_repository,
)
from app.models.auth import BaseResponse, ResendVerificationRequest, TokenResponse, UserLogin
from app.models.user import UserCreate, UserResponse
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.user_libraries_repo import UserLibraryDb
from app.repositories.models.user_repo import NewUserDb, NotificationSettingsSchemaDb
from app.helpers.helper_service import (
    NICKNAME_RULES,
    is_valid_nickname,
    create_token,
    generate_uuid,
    hash_password,
    now_iso,
    verify_password,
)
from app.helpers.helper_user_service import get_current_user
from app.services.email_services import EmailService
from app.repositories.models.email_verification_repo import EmailVerificationTokenDb
from app.config import API_URL, APP_URL, TOKEN_EXPIRY_HOURS, ENVIRONMENT, REGISTRATION_ENABLED
from app.repositories.abstractions.email_verification_repository import (
    EmailVerificationRepository,
)


auth_router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)
VERIFY_PATH = "/api/auth/verify-email"
REDIRECT_URL = f"{APP_URL}/auth"

# Minimum delay between two verification emails to the same address.
# In-process only (single worker). The limits per address are in
# app/helpers/rate_limit.py (F4-11).
RESEND_COOLDOWN_SECONDS = 60
_last_verification_sent: dict[str, float] = {}
_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(16))
RESEND_GENERIC_MESSAGE = (
    "If an account with this email exists and is not verified yet, "
    "a new verification email has been sent."
)


async def _send_verification_email(
    email: str,
    nickname: str,
    verification_repo: EmailVerificationRepository,
    email_service: EmailService,
) -> bool:
    """Create a fresh one-time token (replacing any previous one for this
    email) and send the welcome/verification email.

    Returns False if sending failed. A failure is logged and never raised:
    the account exists anyway and the user can ask for a new email via
    POST /auth/resend-verification.
    """
    token = secrets.token_urlsafe(32)  # 43-char URL-safe string
    expires_at = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRY_HOURS)
    await verification_repo.save_token(
        EmailVerificationTokenDb(token=token, email=email, expires_at=expires_at)
    )
    _last_verification_sent[email] = time.monotonic()
    try:
        await email_service.send_welcome_email(
            to=email,
            nickname=nickname,
            verification_url=f"{API_URL}{VERIFY_PATH}?token={token}",
        )
        return True
    except Exception:
        logger.exception("Failed to send verification email", extra={"EmailType": "welcome"})
        return False

@auth_router.post("/register", response_model=BaseResponse)
async def register(
    request: Request,
    user_data: UserCreate,
    users_repo: UserRepository = Depends(get_user_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
    email_service: EmailService = Depends(get_email_services),
    verification_repo: EmailVerificationRepository = Depends(
        get_email_verification_repository
    ),
):
    if not REGISTRATION_ENABLED:
        raise HTTPException(status_code=403, detail="Registration is closed")
    rate_limit.limit_and_count(rate_limit.REGISTER_IP, rate_limit.client_ip(request))
    # Check if email already exists
    existing = await users_repo.get_by_email(user_email=user_data.email)
    if existing:
        if not existing.is_email_verified:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Email already registered but not verified yet. "
                    "Request a new verification email."
                ),
            )
        raise HTTPException(status_code=400, detail="Email already registered")

    user_data.nickname = user_data.nickname.strip()
    if not is_valid_nickname(user_data.nickname):
        raise HTTPException(status_code=400, detail=NICKNAME_RULES)

    # Check if nickname already exists
    existing_nickname = await users_repo.get_by_nickname(user_data.nickname)
    if existing_nickname:
        raise HTTPException(status_code=400, detail="Nickname already taken")

    password = user_data.password
    #check password validity
    
    if (ENVIRONMENT != "development"):
        if len(password) < 12:
            raise HTTPException(status_code=400, detail="Password must be at least 12 characters long")
        if len(password) > 60:
            raise HTTPException(status_code=400, detail="Password must not exceed 60 characters")
        if (password.lower() == user_data.nickname.lower() or password.lower() == user_data.email.lower()):
            raise HTTPException(status_code=400, detail="Password must be different from other input data")

    # Create the new user
    user_id = generate_uuid()

    is_email_verified = False
    if (ENVIRONMENT == "development"):
        is_email_verified= True
        
    user = NewUserDb(
        id=user_id,
        email=user_data.email,
        password_hash=hash_password(password),
        nickname=user_data.nickname,
        avatar_url=None,
        theme_preference="dark",
        bgg_username=None,
        created_at=now_iso(),
        is_email_verified=is_email_verified,
        notification_settings=NotificationSettingsSchemaDb(
            email_enabled=True, in_app_enabled=True
        ),
        oauth_accounts=[],
    )

    await users_repo.create(user)

    user_library = UserLibraryDb(user_id=user_id, games=[])
    # Create user library
    await user_libraries_repo.create(user_library)

    created_user = await users_repo.get_by_id(user_id)
    if created_user is None:
        raise Exception("internal error during user creation")

    if (ENVIRONMENT == "development"):
        return BaseResponse(message="User Created")
    
    await _send_verification_email(
        created_user.email, created_user.nickname, verification_repo, email_service
    )

    return BaseResponse(message="User Created")

@auth_router.post("/resend-verification", response_model=BaseResponse)
async def resend_verification(
    request: Request,
    body: ResendVerificationRequest,
    users_repo: UserRepository = Depends(get_user_repository),
    email_service: EmailService = Depends(get_email_services),
    verification_repo: EmailVerificationRepository = Depends(
        get_email_verification_repository
    ),
):
    """Send a new verification email (the previous link stops working).

    The response is always the same, whether the account exists, is already
    verified or is rate-limited, so the endpoint cannot be used to discover
    which emails are registered.
    """
    rate_limit.limit_and_count(rate_limit.RESEND_IP, rate_limit.client_ip(request))
    user = await users_repo.get_by_email(body.email)
    if user and not user.is_email_verified:
        last_sent = _last_verification_sent.get(user.email)
        if last_sent is None or time.monotonic() - last_sent >= RESEND_COOLDOWN_SECONDS:
            await _send_verification_email(
                user.email, user.nickname, verification_repo, email_service
            )
    return BaseResponse(message=RESEND_GENERIC_MESSAGE)


def _log_failed_login(reason: str, user_id: uuid.UUID | None) -> None:
    logger.warning(
        "Login failed: %(Reason)s",
        {"Reason": reason},
        extra={"TargetUserId": str(user_id)} if user_id else None,
    )


@auth_router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    response: Response,
    credentials: UserLogin,
    users_repo: UserRepository = Depends(get_user_repository),
):
    identifier = credentials.identifier.strip()
    # Only failed attempts count (below): one mistake costs nothing. Two keys:
    # the address (many accounts from one place) and the account (many
    # addresses against one account).
    ip = rate_limit.client_ip(request)
    identifier_key = identifier.lower()
    rate_limit.enforce(rate_limit.LOGIN_IP, ip)
    rate_limit.enforce(rate_limit.LOGIN_IDENTIFIER, identifier_key)
    # Determine lookup strategy: if it contains '@' treat as email, else as nickname
    if "@" in identifier:
        user_dto = await users_repo.get_by_email(user_email=identifier)
    else:
        user_dto = await users_repo.get_by_nickname(identifier)

    # Same answer and (roughly) the same time for "unknown user" and "wrong
    # password": checking against a dummy hash keeps bcrypt's cost on both
    # paths, so responses do not reveal which accounts exist.
    password_hash = user_dto.password_hash if user_dto else _DUMMY_PASSWORD_HASH
    password_ok = verify_password(credentials.password, password_hash)
    if not user_dto or not password_ok:
        rate_limit.LOGIN_IP.record(ip)
        rate_limit.LOGIN_IDENTIFIER.record(identifier_key)
        # never the identifier typed in: it may be an email (docs/LOGGING.md)
        if user_dto:
            _log_failed_login("wrong password", user_dto.id)
        else:
            _log_failed_login("unknown user", None)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # The password was right: the account's counter starts again. The
    # address's does not, or one own account would reset it at will.
    rate_limit.LOGIN_IDENTIFIER.reset(identifier_key)

    # Only revealed to someone who knows the password.
    if not user_dto.is_email_verified:
        _log_failed_login("email not verified", user_dto.id)
        raise HTTPException(
            status_code=403,
            detail="Email not verified. Check your inbox or request a new verification email.",
        )

    token = create_token(user_dto.id, user_dto.email, user_dto.token_version)
    user = UserResponse(**user_dto.model_dump(mode="json"))
    if wants_cookie(request):
        # web: the session is the HttpOnly cookie, the token stays out of JavaScript
        set_auth_cookie(response, token)
        return TokenResponse(user=user)
    return TokenResponse(access_token=token, user=user)


@auth_router.get("/me", response_model=UserResponse)
async def get_me(current_user: UserResponse = Depends(get_current_user)):
    return UserResponse(**current_user.model_dump())


@auth_router.post("/logout", response_model=BaseResponse)
async def logout(response: Response):
    # Clears the HttpOnly auth cookie set by the Google OAuth flow. Returns 200
    # regardless of whether a cookie was actually present — idempotent on purpose.
    clear_auth_cookie(response)
    return BaseResponse(message="Logged out")


@auth_router.post("/refresh", response_model=TokenResponse)
async def refresh_session(
    request: Request,
    response: Response,
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
):
    """A new token, valid SESSION_DAYS from now (F5-10). The app calls it at
    every start, so who uses it never has to log in again. A login with the
    cookie (Google on the web) gets the new cookie too; the app keeps the token
    of the body only if it had one."""
    user = await users_repo.get_by_id(current_user.id)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    token = create_token(user.id, user.email, user.token_version)
    if wants_cookie(request):
        # also for a page that still held a Bearer token in localStorage: it
        # moves to the cookie and the frontend drops the stored token
        set_auth_cookie(response, token)
        return TokenResponse(user=current_user)
    if not request.headers.get("authorization"):
        set_auth_cookie(response, token)
    return TokenResponse(access_token=token, user=current_user)


@auth_router.post("/logout-all", response_model=BaseResponse)
async def logout_everywhere(
    response: Response,
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
):
    """Sign out of all devices (F5-10): every token issued so far, this one
    included, stops working at once."""
    await users_repo.increment_token_version(current_user.id)
    logger.info("Signed out of all devices")
    clear_auth_cookie(response)
    return BaseResponse(message="Signed out of all devices")


# ---------------------------------------------------------------------------
# Verify email  (no authentication required)
# ---------------------------------------------------------------------------


@auth_router.get("/verify-email")
async def verify_email(
    token: str,
    user_repo: UserRepository = Depends(get_user_repository),
    verification_repo: EmailVerificationRepository = Depends(
        get_email_verification_repository
    ),
):
    # 1. Look up the token — reject unknown tokens immediately
    token_record = await verification_repo.get_by_token(token)
    if not token_record:
        raise HTTPException(
            status_code=404,
            detail="Verification link is invalid or has already been used.",
        )

    # 2. Check expiry
    if datetime.now(timezone.utc) > token_record.expires_at:
        # Clean up the stale token before rejecting. Returned, not raised:
        # an exception would roll the deletion back with the rest of the
        # request's unit of work (F4-01).
        await verification_repo.delete_token(token)
        return JSONResponse(
            status_code=410,
            content={
                "detail": "Verification link has expired. Please register again or request a new link."
            },
        )

    # 3. Mark the user as verified
    user = await user_repo.get_by_email(token_record.email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    await user_repo.set_email_verified(token_record.email)

    # 4. Consume the token — one-time use, delete it now
    await verification_repo.delete_token(token)

    # 5. Redirect to the login page
    return RedirectResponse(url=REDIRECT_URL, status_code=302)
