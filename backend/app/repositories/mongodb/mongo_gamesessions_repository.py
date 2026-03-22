# from datetime import datetime
# from typing import Any, List
# import uuid

# from app.db import db
# from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
# from app.helpers.helper_service import now_iso
# from app.repositories.models.game_session_repo import (
#     GameSessionCreateDb,
#     GameSessionDb,
#     GameSessionFilter,
#     GameSessionParticipantState,
#     GameSessionUpdateDb,
# )


# class MongoGameSessionsRepository(GameSessionsRepository):

#     async def get_by_id(self, gamesession_id: uuid.UUID) -> GameSessionDb | None:
#         response = await db.gamesessions.find_one(
#             {"id": str(gamesession_id)}, {"_id": 0}
#         )
#         if response == None:
#             return response
#         return GameSessionDb.model_validate(response)

#     async def get_all(self, limit: int = 1000) -> List[GameSessionDb] | None:
#         response = await db.gamesessions.find().sort("created_at", -1).to_list(limit)
#         return [GameSessionDb.model_validate(item) for item in response]

#     # todo: find a way to possibly pass the order
#     async def find_all(self, filters: GameSessionFilter, limit: int = 500) -> List[GameSessionDb]:
#         query: dict[str, Any]  = {"participants.user_id": str(filters.user_id)}
#         if filters.group_id:
#             query["play_group_id"] = str(filters.group_id)
#         if filters.status:
#             query["status"] = filters.status.value
#         elif not filters.include_closed:
#             query["status"] = {"$nin": ["closed", "cancelled"]}
        
#         response = await db.gamesessions.find(query, {"_id": 0}).to_list(limit)
#         return [GameSessionDb.model_validate(item) for item in response]

#     async def update(
#         self, gamesession_id: uuid.UUID, update_data: GameSessionUpdateDb
#     ) -> None:
#         update_dict = update_data.model_dump(mode="json", exclude_unset=True)
#         await db.gamesessions.update_one({"id": str(gamesession_id)}, update_dict)

#     async def create(self, gamesession: GameSessionCreateDb) -> None:
#         raw_dto = gamesession.model_dump(mode="json")
#         await db.gamesessions.insert_one(raw_dto)

#     async def update_session_status_response(
#         self,
#         session_id: uuid.UUID,
#         user_id: uuid.UUID,
#         response: GameSessionParticipantState,
#     ) -> None:
#         await db.gamesessions.update_one(
#             {"id": str(session_id), "participants.user_id": str(user_id)},
#             {
#                 "$set": {
#                     "participants.$.status": response,
#                     "participants.$.responded_at": now_iso(),
#                 }
#             },
#         )

#     async def close_session(
#         self,
#         gamesession_id: uuid.UUID,
#         final_date: datetime,
#         final_boardgame_id: uuid.UUID,
#     ) -> None:
#         await db.gamesessions.update_one(
#             {"id": str(gamesession_id)},
#             {
#                 "$set": {
#                     "status": "closed",
#                     "final_date": final_date,
#                     "final_boardgame_id": str(final_boardgame_id),
#                 }
#             },
#         )

#     async def remove_session_date_vote(
#         self, gamesession_id: uuid.UUID, user_id: uuid.UUID
#     ) -> None:
#         await db.gamesessions.update_one(
#             {"id": str(gamesession_id)},
#             {"$pull": {"date_poll.votes": {"user_id": str(user_id)}}},
#         )

#     async def add_session__datevote(
#         self, gamesession_id: uuid.UUID, user_id: uuid.UUID, option_id: uuid.UUID
#     ) -> None:
#         await db.gamesessions.update_one(
#             {"id": str(gamesession_id)},
#             {
#                 "$push": {
#                     "date_poll.votes": {
#                         "user_id": str(user_id),
#                         "option_id": str(option_id),
#                         "voted_at": now_iso(),
#                     }
#                 }
#             },
#         )
        
#     async def remove_session_game_vote(
#         self, gamesession_id: uuid.UUID, user_id: uuid.UUID
#     ) -> None:
#         await db.gamesessions.update_one(
#             {"id": str(gamesession_id)},
#             {"$pull": {"game_poll.votes": {"user_id": str(user_id)}}},
#         )

#     async def add_session_game_vote(
#         self, gamesession_id: uuid.UUID, user_id: uuid.UUID, option_id: uuid.UUID
#     ) -> None:
#         await db.gamesessions.update_one(
#             {"id": str(gamesession_id)},
#             {
#                 "$push": {
#                     "game_poll.votes": {
#                         "user_id": str(user_id),
#                         "option_id": str(option_id),
#                         "voted_at": now_iso(),
#                     }
#                 }
#             },
#         )

#     async def cancel_session(self, gamesession_id: uuid.UUID) -> None:
#         await db.gamesessions.update_one(
#             {"id": str(gamesession_id)}, {"$set": {"status": "cancelled"}}
#         )
#         # todo: maybe update also the datemodify?
