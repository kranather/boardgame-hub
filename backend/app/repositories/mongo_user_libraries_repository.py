from typing import Optional

from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.db import db


class MongoUserLibrariesRepository(UserLibrariesRepository):

    async def create(self, user_id: str,  games: dict) -> Optional[dict]:
        await db.user_libraries.insert_one({"user_id": user_id, "games": games})