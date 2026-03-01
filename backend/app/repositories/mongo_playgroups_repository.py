from typing import Optional

from app.db import db
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository

class MongoPlaygroupRepository(PlaygroupRepository):

    async def get_by_id(self, playgroup_id: str) -> Optional[dict]:
        return await db.playgroups.find_one({"id": playgroup_id}, {"_id": 0})
