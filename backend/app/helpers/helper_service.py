from datetime import datetime, timedelta, timezone
import re
import uuid
import bcrypt
import jwt

from ..config import JWT_ALGORITHM, JWT_SECRET, SESSION_DAYS


def generate_uuid() -> uuid.UUID:
    return uuid.uuid4()

# Nicknames: 3-30 letters (any alphabet), digits, "_", "." or "-". No "@":
# login treats an identifier containing "@" as an email. No spaces or
# markup characters (F1-13).
NICKNAME_PATTERN = re.compile(r"^[\w.\-]{3,30}$")
NICKNAME_RULES = (
    "Nickname must be 3-30 characters: letters, digits, '_', '.' or '-'"
)
GROUP_NAME_MAX_LENGTH = 60


def is_valid_nickname(nickname: str) -> bool:
    return bool(NICKNAME_PATTERN.fullmatch(nickname))


def clean_group_name(name: str) -> str | None:
    """Return the trimmed group name, or None if it is empty, too long or
    contains control characters (e.g. newlines)."""
    name = name.strip()
    if not name or len(name) > GROUP_NAME_MAX_LENGTH or not name.isprintable():
        return None
    return name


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


def create_token(user_id: uuid.UUID, email: str, token_version: int) -> str:
    """The application token. `ver` is the user's token_version: raising it
    ("sign out of all devices") invalidates every token issued before (F5-10)."""
    user_id_str = str(user_id)
    payload = {
        "sub": user_id_str,
        "email": email,
        "ver": token_version,
        "exp": datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
