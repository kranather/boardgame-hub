from pydantic import BaseModel


# todo: check for all parts in code that use dict instead of UserLibrariesGame
class UserLibrariesGame(BaseModel):
    boardgame_id: str
    is_visible: bool = True
    added_at: str
