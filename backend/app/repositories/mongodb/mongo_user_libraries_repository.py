# from typing import List
# import uuid
# from app.repositories.abstractions.user_libraries_repository import (
#     UserLibrariesRepository,
# )
# from app.db import db
# from app.helpers.helper_service import now_iso
# from app.repositories.models.user_libraries_repo import UserLibraryDb


# class MongoUserLibrariesRepository(UserLibrariesRepository):

#     async def create(self, user_library: UserLibraryDb) -> None:
#         raw_library_dto = user_library.model_dump(mode="json")
#         await db.user_libraries.insert_one(raw_library_dto)

#     async def get_by_user_id(self, user_id: uuid.UUID) -> UserLibraryDb | None:
#         response = await db.user_libraries.find_one({"user_id": str(user_id)})
#         if response == None:
#             return response
#         return UserLibraryDb.model_validate(response)

#     async def get_by_user_ids(
#         self, user_ids: list[uuid.UUID], limit: int = 100
#     ) -> List[UserLibraryDb] | None:
#         user_ids_str = [str(uid) for uid in user_ids]
#         response = await db.user_libraries.find(
#             {"user_id": {"$in": user_ids_str}}, {"_id": 0}
#         ).to_list(limit)
#         return [UserLibraryDb.model_validate(item) for item in response]

#     async def add_boardgame(
#         self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
#     ) -> None:
#         await db.user_libraries.update_one(
#             {"user_id": str(user_id)},
#             {
#                 "$push": {
#                     "games": {
#                         "boardgame_id": str(boardgame_id),
#                         "is_visible": is_visible,
#                         "added_at": now_iso(),
#                     }
#                 }
#             },
#             upsert=True,
#         )

#     async def remove_boardgame(
#         self, user_id: uuid.UUID, boardgame_id: uuid.UUID
#     ) -> None:
#         await db.user_libraries.update_one(
#             {"user_id": str(user_id)},
#             {"$pull": {"games": {"boardgame_id": str(boardgame_id)}}},
#         )

#     async def set_visibility(
#         self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
#     ) -> None:
#         await db.user_libraries.update_one(
#             {"user_id": str(user_id), "games.boardgame_id": str(boardgame_id)},
#             {"$set": {"games.$.is_visible": is_visible}},
#         )
