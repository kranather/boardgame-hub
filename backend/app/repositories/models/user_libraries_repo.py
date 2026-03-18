import uuid
from litellm import BaseModel, ConfigDict

from app.helpers.helper_service import now_iso_str

class UserLibraryGameDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    boardgame_id: uuid.UUID
    is_visible: bool = True
    added_at: str = now_iso_str()


class UserLibraryDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    user_id: uuid.UUID
    games: list[UserLibraryGameDb] = []
