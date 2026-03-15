import uuid

import jwt
from fastapi import Depends, HTTPException, security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import JWT_SECRET, JWT_ALGORITHM
from app.dependencies import get_user_repository
from app.repositories.abstractions.user_repository import UserRepository
from app.models.user import UserResponse

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    repo: UserRepository = Depends(get_user_repository),
) -> UserResponse:
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(
            credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM]
        )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")

        user_id_uuid = uuid.UUID(user_id)
        user_dto = await repo.get_by_id(user_id=user_id_uuid)
        if not user_dto:
            raise HTTPException(status_code=401, detail="User not found")

        return UserResponse(**user_dto.model_dump(mode="json"))
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
