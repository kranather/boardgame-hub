from datetime import datetime, timedelta, timezone
import hashlib
import uuid
import bcrypt
import httpx
import jwt

from ..config import HAVEIBEENPWNED_URL, JWT_EXPIRATION_HOURS, JWT_SECRET, JWT_ALGORITHM


def generate_uuid() -> uuid.UUID:
    return uuid.uuid4()

def normalize_email(email: str) -> str:
    """Canonical form used to store and compare emails (F1-09).

    Emails are compared case-insensitively everywhere: Google returns
    lowercase addresses, users type whatever case they like. The database
    enforces it with a unique index on lower(email).
    """
    return email.strip().lower()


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


#todo: move into a new auth_service? Maybe
async def is_password_pwned(password: str) -> bool:
    sha1 = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = sha1[:5], sha1[5:]

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{HAVEIBEENPWNED_URL}/range/{prefix}",
            headers={"Add-Padding": "true"},  # makes responses uniform-length for better privacy
        )
        response.raise_for_status()

    # Each line is "HASHSUFFIX:COUNT"
    hashes = (line.split(":") for line in response.text.splitlines())
    return any(h == suffix for h, _ in hashes)