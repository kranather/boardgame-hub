import jwt
from fastapi import Depends, HTTPException, security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import JWT_SECRET, JWT_ALGORITHM
from app.dependencies import get_user_repository
from app.repositories.abstractions.user_repository import UserRepository

security = HTTPBearer(auto_error=False)

async def get_current_user(
          credentials: HTTPAuthorizationCredentials = Depends(security),
          repo: UserRepository = Depends(get_user_repository)) -> dict:
        if not credentials:
            raise HTTPException(status_code=401, detail="Not authenticated")
        try:
            payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(status_code=401, detail="Invalid token")
            
            user = await repo.get_by_id(user_id=user_id)
            if not user:
                raise HTTPException(status_code=401, detail="User not found")
            return user
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")
