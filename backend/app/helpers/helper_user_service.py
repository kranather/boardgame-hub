import uuid

import jwt
from fastapi import Cookie, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import JWT_SECRET, JWT_ALGORITHM
from app.dependencies import get_user_repository
from app.repositories.abstractions.user_repository import UserRepository
from app.models.user import UserResponse
from app.request_logging import set_current_user_id

# Name of the HttpOnly cookie that carries the application JWT after a Google
# OAuth login. Kept as a module-level constant so that the Google auth router
# and this helper stay in sync.
AUTH_COOKIE_NAME = "auth_token"

bearer_scheme = HTTPBearer(auto_error=False)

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
        set_current_user_id(user_id_uuid)  # UserId of the request log (F7-02)

        return UserResponse(**user_dto.model_dump(mode="json"))
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
