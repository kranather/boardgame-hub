"""Creation of the account of someone who signs in with Google for the first
time, shared by the web flow (callback) and the mobile flow (F4-10)."""
import re
import secrets
import uuid
from urllib.parse import urlparse

from app.helpers.helper_service import (
    generate_uuid,
    hash_password,
    is_valid_nickname,
    now_iso,
)
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.user_libraries_repo import UserLibraryDb
from app.repositories.models.user_repo import (
    NewUserDb,
    NotificationSettingsSchemaDb,
    OAuthAccountSchemaDb,
    UserUpdateDb,
)

_NICKNAME_BASE_MAX = 20
_NICKNAME_MIN = 3
# "_" is a word character for the regex but is dropped like "." and "-"
_NOT_NICKNAME_CHARS = re.compile(r"[\W_]")
_ATTEMPTS_SHORT_SUFFIX = 10
_ATTEMPTS_TOTAL = 30


def nickname_base(email: str) -> str:
    """The nickname the email suggests, always valid (3-30 characters).

    The part before "@" without any character the nickname rules do not allow
    ("+", ".", "_", "-"...), at most 20 characters; too short ones (a local
    part of one or two characters) get "user" appended.
    """
    base = _NOT_NICKNAME_CHARS.sub("", email.split("@")[0])[:_NICKNAME_BASE_MAX]
    if len(base) < _NICKNAME_MIN:
        base = f"{base}user"
    return base


async def generate_unique_nickname(email: str, users_repo: UserRepository) -> str:
    """`nickname_base`, or the base with a random suffix if it is taken.

    Suffixes are tried until one is free: 4 hex digits first, then 8 (the
    first 10 attempts are not enough only in a very crowded namespace).
    """
    base = nickname_base(email)
    candidate = base
    for attempt in range(_ATTEMPTS_TOTAL):
        if is_valid_nickname(candidate) and not await users_repo.get_by_nickname(candidate):
            return candidate
        nbytes = 2 if attempt < _ATTEMPTS_SHORT_SUFFIX else 4
        candidate = f"{base[:15]}_{secrets.token_hex(nbytes)}"
    raise RuntimeError("no free nickname found")


async def create_google_user(
    users_repo: UserRepository,
    user_libraries_repo: UserLibrariesRepository,
    *,
    email: str,
    avatar_url: str | None,
    oauth_account: OAuthAccountSchemaDb,
) -> uuid.UUID:
    """Create the verified account and its empty library; returns the user id."""
    user_id = generate_uuid()
    await users_repo.create(
        NewUserDb(
            id=user_id,
            email=email,
            password_hash=hash_password(secrets.token_hex(32)),
            nickname=await generate_unique_nickname(email, users_repo),
            avatar_url=avatar_url,
            theme_preference="dark",
            bgg_username=None,
            created_at=now_iso(),
            is_email_verified=True,
            notification_settings=NotificationSettingsSchemaDb(
                email_enabled=True, in_app_enabled=True
            ),
            oauth_accounts=[oauth_account],
        )
    )
    await user_libraries_repo.create(UserLibraryDb(user_id=user_id, games=[]))
    return user_id


def _is_google_photo(url: str) -> bool:
    host = urlparse(url).hostname or ""
    return host == "googleusercontent.com" or host.endswith(".googleusercontent.com")


async def refresh_google_avatar(
    users_repo: UserRepository,
    user_id: uuid.UUID,
    current: str | None,
    picture: str | None,
) -> str | None:
    """Keep the Google photo up to date at every Google sign-in (GH-8).

    It used to be saved only when the account was created: when Google
    changed the address, the old one stopped loading. A photo the user set in
    Settings (any other address) is never replaced. Returns the avatar to use.
    """
    if not picture or picture == current:
        return current
    if current and not _is_google_photo(current):
        return current
    await users_repo.update(user_id, UserUpdateDb(avatar_url=picture))
    return picture
