
# from app.repositories.abstractions.email_verification_repository import EmailVerificationRepository
# from app.repositories.models.email_verification_repo import EmailVerificationTokenDb
# from app.db import db


# class MongoEmailVerificationRepository(EmailVerificationRepository):
    
#     async def save_token(self, token_data: EmailVerificationTokenDb) -> None:
#         #If a token already exists for that email,
#         #it is overwritten, so a user who registers twice always has only one valid token
#         await db.email_verification_tokens.update_one(
#             {"email": token_data.email},
#             {"$set": token_data.model_dump()},
#             upsert=True,
#         )
    
#     async def get_by_token(self, token: str) -> EmailVerificationTokenDb | None:
#         response = await db.email_verification_tokens.find_one({"token": token}, {"_id": 0})
#         if not response:
#             return None
#         return EmailVerificationTokenDb.model_validate(response)

#     async def delete_token(self, token: str) -> None:
#         await db.email_verification_tokens.delete_one({"token": token})