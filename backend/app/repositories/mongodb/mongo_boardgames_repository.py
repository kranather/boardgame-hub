# from typing import Any, List
# import uuid

# from app.db import db
# from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
# from app.repositories.models.boardgame_repo import BoardGameDb, BoardGameFilter, NewBoardGameDb, UpdateBoardGameDb


# class MongoBoardGameRepository(BoardgamesRepository):
    
#     async def get_by_id(self, boardgame_id: uuid.UUID) -> BoardGameDb | None:
#         response = await db.boardgames.find_one({"id": str(boardgame_id)}, {"_id": 0})
#         if response == None:
#             return response
#         return BoardGameDb.model_validate(response)

#     async def get_by_bgg_id(self, bgg_id: str) -> BoardGameDb | None:
#         response = await db.boardgames.find_one({"bgg_id": bgg_id}, {"_id": 0})
#         if response == None:
#             return response
#         return BoardGameDb.model_validate(response)

#     async def get_all(self, limit: int = 1000) -> List[BoardGameDb] | None:
#         response = await db.boardgames.find().to_list(limit)
#         return [BoardGameDb.model_validate(doc) for doc in response]

#     async def update(self, boardgame_id: uuid.UUID, update_data: UpdateBoardGameDb):
#         raw_dto = update_data.model_dump(mode="json")
#         return await db.boardgames.update_one({"id": str(boardgame_id)}, {"$set": raw_dto})

#     async def create(self, boardgame: NewBoardGameDb) -> None:
#         raw_dto = boardgame.model_dump(mode="json")
#         return await db.boardgames.insert_one(raw_dto)

#     async def find_all(self, filter: BoardGameFilter, limit: int = 500) -> List[BoardGameDb]:
#         query: dict[str, Any] = {}
#         if filter.game_ids:
#             query["id"] = {"$in": [str(id) for id in filter.game_ids]}
#         if filter.canonical_name:
#             query["canonical_name"] = {"$regex": filter.canonical_name, "$options": "i"}
#         if filter.min_players:
#             query["min_players"] = {"$lte": filter.min_players}
#         if filter.max_players:
#             query["max_players"] = {"$gte": filter.max_players}
#         if filter.min_weight:
#             query.setdefault("weight", {})["$gte"] = filter.min_weight
#         if filter.max_weight:
#             query.setdefault("weight", {})["$lte"] = filter.max_weight
#         if filter.min_time:
#             query.setdefault("playing_time", {})["$gte"] = filter.min_time
#         if filter.max_time:
#             query.setdefault("playing_time", {})["$lte"] = filter.max_time
#         if filter.genres:
#             query["genres"] = {"$in": filter.genres}
        
#         response = await db.boardgames.find(query, {"_id": 0}).to_list(limit)
#         return [BoardGameDb.model_validate(doc) for doc in response]
