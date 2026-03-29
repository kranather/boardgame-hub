from pydantic import BaseModel
from app.models.user import UserResponse


class UserLogin(BaseModel):
    identifier: str  # email or nickname
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class BaseResponse(BaseModel):
    message: str