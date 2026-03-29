import hashlib
import hmac
import secrets
import urllib.parse
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
import httpx
import jwt as pyjwt

from app.config import (
    APP_URL,
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REDIRECT_URI,
    GOOGLE_SCOPES,
    JWT_SECRET,
    SCOPE_CALENDAR_CALENDARS,
    SCOPE_CALENDAR_EVENTS,
)
from app.dependencies import get_user_libraries_repository, get_user_repository
from app.helpers.helper_user_service import get_current_user
from app.models.user import UserResponse
from app.helpers.helper_service import create_token, generate_uuid, hash_password, now_iso
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.user_libraries_repo import UserLibraryDb
from app.repositories.models.user_repo import (
    NewUserDb,
    NotificationSettingsSchemaDb,
    OAuthAccountSchemaDb,
    OAuthProvider,
)

google_auth_router = APIRouter(prefix="/auth/google", tags=["auth-google"])

_GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


# ---------------------------------------------------------------------------
# CSRF state helpers (stateless HMAC — no server-side storage needed)
# ---------------------------------------------------------------------------

def _make_state() -> str:
    """Generate a signed state token to prevent CSRF."""
    nonce = secrets.token_urlsafe(16)
    sig = hmac.new(JWT_SECRET.encode(), nonce.encode(), hashlib.sha256).hexdigest()[:16]
    return f"{nonce}.{sig}"


def _verify_state(state: str) -> bool:
    """Verify a state token returned by Google matches one we issued."""
    try:
        nonce, sig = state.split(".", 1)
        expected = hmac.new(JWT_SECRET.encode(), nonce.encode(), hashlib.sha256).hexdigest()[:16]
        return hmac.compare_digest(sig, expected)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@google_auth_router.get("/login")
async def google_login():
    """Redirect the browser to Google's OAuth consent screen."""
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google OAuth non configurato")

    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(GOOGLE_SCOPES),
        "access_type": "offline",
        "state": _make_state(),
        # Always show the consent screen so granted_scopes is always fresh
        "prompt": "consent",
    }
    return RedirectResponse(url=_GOOGLE_AUTH_URL + "?" + urllib.parse.urlencode(params))


@google_auth_router.get("/callback")
async def google_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    users_repo: UserRepository = Depends(get_user_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(get_user_libraries_repository),
):
    """Handle the redirect back from Google.

    Flow:
    1. Verify CSRF state
    2. Exchange authorization code for tokens
    3. Decode id_token to get user identity
    4. Find existing user by email (merge) or create a new one
    5. Persist the OAuth account entry with granted scopes
    6. Issue our own JWT and redirect to the frontend
    """

    # User denied access on the Google consent screen
    if error:
        return RedirectResponse(url=f"{APP_URL}/auth?error=google_denied", status_code=302)

    if not code or not state:
        raise HTTPException(status_code=400, detail="Parametri OAuth mancanti")

    if not _verify_state(state):
        raise HTTPException(status_code=400, detail="OAuth state non valido (possibile CSRF)")

    # ------------------------------------------------------------------
    # Exchange authorization code → tokens
    # ------------------------------------------------------------------
    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            _GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )

    if token_resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Errore nello scambio del codice Google")

    token_data = token_resp.json()

    id_token_raw = token_data.get("id_token")
    if not id_token_raw:
        raise HTTPException(status_code=502, detail="id_token mancante nella risposta Google")

    # ------------------------------------------------------------------
    # Decode id_token to extract user identity
    # In development we skip RS256 signature verification.
    # In production: fetch Google's JWKS and verify properly.
    # ------------------------------------------------------------------
    user_info = pyjwt.decode(
        id_token_raw,
        options={"verify_signature": False},
        algorithms=["RS256"],
    )

    email: str = user_info.get("email", "").lower().strip()
    if not email:
        raise HTTPException(status_code=502, detail="Email non trovata nel token Google")

    # Scopes actually granted by the user (space-separated in the token response)
    granted_scopes: list[str] = token_data.get("scope", "").split()

    oauth_account = OAuthAccountSchemaDb(
        provider=OAuthProvider.GOOGLE,
        email=email,
        granted_scopes=granted_scopes,
    )

    # ------------------------------------------------------------------
    # Find existing user → merge, or create a brand new one
    # ------------------------------------------------------------------
    existing_user = await users_repo.get_by_email(email)

    if existing_user:
        # Merge: update the OAuth account entry (refreshes granted_scopes)
        await users_repo.upsert_oauth_account(existing_user.id, oauth_account)
        user_id = existing_user.id
    else:
        # New user — derive a nickname from the email local part
        raw_nickname = email.split("@")[0].replace(".", "").replace("_", "").replace("-", "")[:20]
        nickname = raw_nickname
        if await users_repo.get_by_nickname(nickname):
            nickname = f"{raw_nickname[:15]}_{secrets.token_hex(2)}"

        user_id = generate_uuid()
        new_user = NewUserDb(
            id=user_id,
            email=email,
            # Random hash — OAuth users never use password login
            password_hash=hash_password(secrets.token_hex(32)),
            nickname=nickname,
            avatar_url=user_info.get("picture"),
            theme_preference="dark",
            bgg_username=None,
            created_at=now_iso(),
            is_email_verified=True,  # Google already verified the email
            notification_settings=NotificationSettingsSchemaDb(
                email_enabled=False, in_app_enabled=True
            ),
            oauth_accounts=[oauth_account],
        )
        await users_repo.create(new_user)
        await user_libraries_repo.create(UserLibraryDb(user_id=user_id, games=[]))

    jwt_token = create_token(user_id, email)

    # Redirect to frontend — the /auth/google page picks up the token from the query param
    return RedirectResponse(
        url=f"{APP_URL}/auth/google?token={jwt_token}",
        status_code=302,
    )


# ---------------------------------------------------------------------------
# Calendar capability helpers
# ---------------------------------------------------------------------------

def has_calendar_events(granted_scopes: list[str]) -> bool:
    """True if the user can create/edit events in their existing calendars."""
    return SCOPE_CALENDAR_EVENTS in granted_scopes


def has_calendar_manage(granted_scopes: list[str]) -> bool:
    """True if the user can create a dedicated BoardGameHub calendar."""
    return SCOPE_CALENDAR_CALENDARS in granted_scopes


# ---------------------------------------------------------------------------
# Incremental authorization — request additional Google scopes after login
# ---------------------------------------------------------------------------

_REAUTHORIZE_REDIRECT_URI = GOOGLE_REDIRECT_URI.replace("/callback", "/reauthorize-callback")

@google_auth_router.get("/reauthorize")
async def google_reauthorize(
    current_user: UserResponse = Depends(get_current_user),
):
    """Redirect an already-logged-in user to Google to grant additional scopes.

    Only the calendar scopes are requested here — identity scopes were already
    granted at first login.  The callback will update granted_scopes in the DB.
    """
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google OAuth non configurato")

    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": _REAUTHORIZE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join([SCOPE_CALENDAR_EVENTS, SCOPE_CALENDAR_CALENDARS]),
        "access_type": "offline",
        "state": _make_state(),
        "prompt": "consent",
        # Hint Google to use the account already linked to this user
        "login_hint": current_user.email,
    }
    return RedirectResponse(url=_GOOGLE_AUTH_URL + "?" + urllib.parse.urlencode(params))


@google_auth_router.get("/reauthorize-callback")
async def google_reauthorize_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
):
    """Handle the redirect back from Google after an incremental scope grant.

    Only updates granted_scopes on the existing OAuth account — no new user or
    new JWT is created.
    """
    if error:
        return RedirectResponse(url=f"{APP_URL}/settings?google_error=denied", status_code=302)

    if not code or not state:
        raise HTTPException(status_code=400, detail="Parametri OAuth mancanti")

    if not _verify_state(state):
        raise HTTPException(status_code=400, detail="OAuth state non valido")

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            _GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": _REAUTHORIZE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )

    if token_resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Errore nello scambio del codice Google")

    token_data = token_resp.json()
    granted_scopes: list[str] = token_data.get("scope", "").split()

    # Merge the newly granted scopes with whatever the user already had
    existing_account = next(
        (a for a in current_user.oauth_accounts if a.provider.value == OAuthProvider.GOOGLE.value),
        None,
    )
    merged_scopes = list(set((existing_account.granted_scopes if existing_account else []) + granted_scopes))

    updated_account = OAuthAccountSchemaDb(
        provider=OAuthProvider.GOOGLE,
        email=existing_account.email if existing_account else current_user.email,
        granted_scopes=merged_scopes,
    )
    await users_repo.upsert_oauth_account(current_user.id, updated_account)

    return RedirectResponse(url=f"{APP_URL}/settings?google_reauth=ok", status_code=302)
