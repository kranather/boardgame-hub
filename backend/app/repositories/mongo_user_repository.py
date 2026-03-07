from typing import Optional
from app.db import db
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.temp_sql.schemas.user_schema import NewUserSchema

class MongoUserRepository(UserRepository):

    async def get_by_id(self, user_id: str) -> dict | None:
        return await db.users.find_one(
            {"id": user_id},
            {"_id": 0, "password_hash": 0}
        )
    
    async def get_by_email(self, user_email: str) -> Optional[dict]:
        return await db.users.find_one(
            {"email": user_email}
        )
    
    async def get_by_nickname(self, user_nickname: str) -> Optional[dict]:
        return await db.users.find_one(
            {"nickname": user_nickname}
        )
    
    async def update(self, user_id: str, update_data: dict) -> None:
        await db.users.update_one(
            {"id": user_id},
            {"$set": update_data}
        )
    
    async def create(self, user: dict) -> None:
        await db.users.insert_one(user)
        
    
            
    
    