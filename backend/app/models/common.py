from typing import Literal

from pydantic import BaseModel


class OAuthAccount(BaseModel):
    provider: Literal["google", "facebook"]
    provider_id: str
    email: str
