from typing import List, Optional
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.db import db
from app.helpers.helper_service import now_iso


class MongoUserLibrariesRepository(UserLibrariesRepository):

    async def create(self, user_id: str, games: dict) -> Optional[dict]:
        return await db.user_libraries.insert_one({"user_id": user_id, "games": games})

    async def get_by_user_id(self, user_id: str) -> Optional[dict]:
        return await db.user_libraries.find_one({"user_id": user_id})

    async def get_by_user_ids(self, user_ids: list, limit: int = 100) -> Optional[List]:
        return await db.user_libraries.find(
            {"user_id": {"$in": user_ids}}, {"_id": 0}
        ).to_list(limit)

    async def add_boardgame(
        self, user_id: str, boardgame_id: str, is_visible: bool = True
    ) -> None:
        await db.user_libraries.update_one(
            {"user_id": user_id},
            {
                "$push": {
                    "games": {
                        "board_game_id": boardgame_id,
                        "is_visible": is_visible,
                        "added_at": now_iso(),
                    }
                }
            },
            upsert=True,
        )

    async def remove_boardgame(self, user_id: str, boardgame_id: str) -> None:
        await db.user_libraries.update_one(
            {"user_id": user_id}, {"$pull": {"games": {"board_game_id": boardgame_id}}}
        )

    async def set_visibility(
        self, user_id: str, boardgame_id: str, is_visible: bool = True
    ) -> None:
        await db.user_libraries.update_one(
            {"user_id": user_id, "games.board_game_id": boardgame_id},
            {"$set": {"games.$.is_visible": is_visible}},
        )
