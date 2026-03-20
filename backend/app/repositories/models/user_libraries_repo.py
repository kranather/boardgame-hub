from datetime import datetime
import uuid
from litellm import BaseModel, ConfigDict

from app.helpers.helper_service import now_iso

class UserLibraryGameDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    boardgame_id: uuid.UUID
    is_visible: bool = True
    added_at: datetime = now_iso()


class UserLibraryDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    user_id: uuid.UUID
    games: list[UserLibraryGameDb] = []
