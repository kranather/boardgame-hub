from typing import List, Optional

from app.db import db
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository


class MongoBoardGameRepository(BoardgamesRepository):
    async def get_by_id(
        self, boardgame_id: str
    ) -> Optional[dict]:  # todo: replace with BoardGame
        return await db.boardgames.find_one({"id": boardgame_id}, {"_id": 0})

    async def get_by_bgg_id(
        self, bgg_id: str
    ) -> Optional[dict]:  # todo: replace with BoardGame
        return await db.boardgames.find_one({"bgg_id": bgg_id}, {"_id": 0})

    async def get_all(
        self, limit: int = 1000
    ) -> Optional[List]:  # todo: replace with BoardGame
        return await db.boardgames.find().to_list(limit)

    async def update(self, boardgame_id: str, update_data: dict):
        return await db.boardgames.update_one({"id": boardgame_id}, update_data)

    async def create(self, boardgame: dict) -> None:
        return await db.boardgames.insert_one(boardgame)

    async def find_all(self, query: dict, limit: int = 500) -> List:
        return await db.boardgames.find(query, {"_id": 0}).to_list(limit)
