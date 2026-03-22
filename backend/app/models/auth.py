from pydantic import BaseModel, EmailStr
from app.models.user import UserResponse


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class BaseResponse(BaseModel):
    message: str