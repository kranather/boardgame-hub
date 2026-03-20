from datetime import datetime, timedelta, timezone
import uuid
import bcrypt
import jwt

from ..config import JWT_EXPIRATION_HOURS, JWT_SECRET, JWT_ALGORITHM


def generate_id() -> str:
    return str(uuid.uuid4())

def generate_uuid() -> uuid.UUID:
    return uuid.uuid4()

def now_iso_str() -> str:
    return datetime.now(timezone.utc).isoformat()

def now_iso() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(user_id: uuid.UUID, email: str) -> str:
    user_id_str = str(user_id)
    payload = {
        "sub": user_id_str,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
