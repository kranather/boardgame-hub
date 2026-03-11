from typing import List
from pydantic import BaseModel


class CollectionImportResponse(BaseModel):
    total_found: int
    imported: int
    skipped: int
    errors: int
    games: List[str]
