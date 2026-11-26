import uuid

import jwt
from fastapi import Cookie, Depends, HTTPException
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


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth_cookie: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
    repo: UserRepository = Depends(get_user_repository),
) -> UserResponse:
    # Authorization header wins over the cookie: explicit beats implicit, and
    # it keeps the legacy email/password Bearer flow unchanged.
    raw_token = credentials.credentials if credentials else auth_cookie
    if not raw_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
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
