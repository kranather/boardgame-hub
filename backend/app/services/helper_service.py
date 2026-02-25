from datetime import datetime, timedelta, timezone
import uuid
import bcrypt
from fastapi import logger
import jwt

from app import db

from ..config import JWT_EXPIRATION_HOURS, JWT_SECRET, JWT_ALGORITHM

    
def generate_id() -> str:
    return str(uuid.uuid4())

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())

def create_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS),
        "iat": datetime.now(timezone.utc)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def create_notification(user_id: str, notification_type: str, title: str, message: str, data: dict = None):
    notification = {
        "id": generate_id(),
        "user_id": user_id,
        "notification_type": notification_type,
        "title": title,
        "message": message,
        "data": data or {},
        "read": False,
        "created_at": now_iso()
    }
    await db.notifications.insert_one(notification)
    logger.info(f"[MOCK EMAIL] To: {user_id} | Subject: {title} | Body: {message}")
    return notification
    
    
        
        