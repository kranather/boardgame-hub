from typing import List
import uuid

from app.db import db
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.models.boardgame import BoardGameDb, UpdateBoardGameDb


class MongoBoardGameRepository(BoardgamesRepository):
    
    async def get_by_id(self, boardgame_id: uuid.UUID) -> BoardGameDb | None:
        response = await db.boardgames.find_one({"id": str(boardgame_id)}, {"_id": 0})
        if response == None:
            return response
        return BoardGameDb.model_validate(response)

    async def get_by_bgg_id(self, bgg_id: str) -> BoardGameDb | None:
        response = await db.boardgames.find_one({"bgg_id": bgg_id}, {"_id": 0})
        if response == None:
            return response
        return BoardGameDb.model_validate(response)

    async def get_all(self, limit: int = 1000) -> List[BoardGameDb] | None:
        response = await db.boardgames.find().to_list(limit)
        return [BoardGameDb.model_validate(doc) for doc in response]

    async def update(self, boardgame_id: uuid.UUID, update_data: UpdateBoardGameDb):
        return await db.boardgames.update_one({"id": str(boardgame_id)}, update_data)

    async def create(self, boardgame: dict) -> None:
        return await db.boardgames.insert_one(boardgame)

    async def find_all(self, ids: List[uuid.UUID], limit: int = 500) -> List[BoardGameDb]:
        str_ids = [str(id) for id in ids]
        response = await db.boardgames.find(str_ids, {"_id": 0}).to_list(limit)
        return [BoardGameDb.model_validate(doc) for doc in response]
