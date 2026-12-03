import uuid

import jwt
from fastapi import Cookie, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import COOKIE_DOMAIN, ENVIRONMENT, JWT_ALGORITHM, JWT_SECRET, SESSION_DAYS
from app.dependencies import get_user_repository
from app.repositories.abstractions.user_repository import UserRepository
from app.models.user import UserResponse
from app.request_logging import set_current_user_id

# Name of the HttpOnly cookie that carries the application JWT after a Google
# OAuth login. Kept as a module-level constant so that the Google auth router
# and this helper stay in sync.
AUTH_COOKIE_NAME = "auth_token"

bearer_scheme = HTTPBearer(auto_error=False)

# The web app asks for its session in the HttpOnly cookie, with this header on
# login and refresh (F5-10). Without it the answer is the token in the body,
# as before: the Android app, and a web page loaded before the change, keep
# working.
AUTH_MODE_HEADER = "X-Auth-Mode"
AUTH_MODE_COOKIE = "cookie"


def wants_cookie(request: Request) -> bool:
    return request.headers.get(AUTH_MODE_HEADER, "").lower() == AUTH_MODE_COOKIE


def set_auth_cookie(response: Response, token: str) -> None:
    """The HttpOnly cookie of the web login with Google (and its renewal).

    Development: frontend on http://localhost:3000, API on http://localhost:8001,
    same site, plain HTTP: SameSite=Lax, no Secure, no Domain (COOKIE_DOMAIN is
    ignored on purpose: a stray value would break localhost). Testing and
    production: frontend and API on subdomains of the same zone, so the cookie
    is scoped to COOKIE_DOMAIN with Secure and SameSite=None; CSRF is handled
    by the custom header (F4-04). It lasts as long as the token (SESSION_DAYS).
    """
    is_development = ENVIRONMENT == "development"
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=SESSION_DAYS * 24 * 3600,
        httponly=True,
        secure=not is_development,
        samesite="lax" if is_development else "none",
        path="/",
        domain=None if is_development else COOKIE_DOMAIN,
    )


def clear_auth_cookie(response: Response) -> None:
    """Same Domain as set_auth_cookie, or the browser keeps the cookie."""
    cookie_domain = None if ENVIRONMENT == "development" else COOKIE_DOMAIN
    response.delete_cookie(key=AUTH_COOKIE_NAME, path="/", domain=cookie_domain)

# CSRF (F4-04). A browser attaches the auth cookie to any request to the API,
# also those started by another site. A page of another site cannot add a
# custom header to a request without a CORS preflight, which the API only
# accepts from its own origins (CORS_ORIGINS). So a request that changes data
# and is authenticated only by the cookie must carry this header, which the
# frontend adds to every call. Requests with the Authorization header need
# nothing: the browser does not attach that by itself.
CSRF_HEADER = "X-Requested-With"
CSRF_HEADER_VALUE = "BoardGameHub"
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth_cookie: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
    repo: UserRepository = Depends(get_user_repository),
) -> UserResponse:
    # Authorization header wins over the cookie: explicit beats implicit, and
    # it keeps the legacy email/password Bearer flow unchanged.
    raw_token = credentials.credentials if credentials else auth_cookie
    if not raw_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if (
        not credentials
        and request.method not in _SAFE_METHODS
        and request.headers.get(CSRF_HEADER) != CSRF_HEADER_VALUE
    ):
        raise HTTPException(status_code=403, detail="Missing CSRF header")
    try:
        payload = jwt.decode(raw_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")

        user_id_uuid = uuid.UUID(user_id)
        user_dto = await repo.get_by_id(user_id=user_id_uuid)
        if not user_dto:
            raise HTTPException(status_code=401, detail="User not found")
        # tokens issued before "sign out of all devices" (F5-10); a token
        # without `ver` predates it and counts as version 0
        if payload.get("ver", 0) != user_dto.token_version:
            raise HTTPException(status_code=401, detail="Session revoked")
        set_current_user_id(user_id_uuid)  # UserId of the request log (F7-02)

        return UserResponse(**user_dto.model_dump(mode="json"))
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
