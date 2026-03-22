# import uuid

# from app.db import db
# from app.repositories.abstractions.user_repository import UserRepository
# from app.repositories.models.user_repo import NewUserDb, UserDb, UserUpdateDb


# class MongoUserRepository(UserRepository):

#     async def get_by_id(self, user_id: uuid.UUID) -> UserDb | None:
#         response = await db.users.find_one({"id": str(user_id)}, {"_id": 0})
#         if response == None:
#             return response
#         return UserDb.model_validate(response)

#     async def get_by_email(self, user_email: str) -> UserDb | None:
#         response = await db.users.find_one({"email": user_email}, {"_id": 0})
#         if response == None:
#             return response
#         return UserDb.model_validate(response)

#     async def get_by_nickname(self, user_nickname: str) -> UserDb | None:
#         response = await db.users.find_one({"nickname": user_nickname}, {"_id": 0})
#         if response == None:
#             return response
#         return UserDb.model_validate(response)

#     async def update(self, user_id: uuid.UUID, update_data: UserUpdateDb) -> None:
#         update_dict = update_data.model_dump(mode="json", exclude_unset=True)
#         await db.users.update_one({"id": str(user_id)}, {"$set": update_dict})

#     async def create(self, user: NewUserDb) -> None:
#         raw_dto = user.model_dump(mode="json")
#         await db.users.insert_one(raw_dto)

#     async def set_email_verified(self, user_email: str) -> None:
#         await db.users.update_one(
#             {"email": user_email}, {"$set": {"is_email_verified": True}}
#         )
