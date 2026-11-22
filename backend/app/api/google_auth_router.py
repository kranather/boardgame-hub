"""Google OAuth 2.0 / OIDC login.

The flow follows the OWASP OAuth2 cheat sheet and OpenID Connect Core 1.0:

  1. `/login`    generates a signed state (JWT, TTL 10 min), an OIDC nonce and
                 a PKCE pair (code_verifier + code_challenge S256). Redirects
                 the user to Google with those parameters.
  2. `/callback` validates the state, exchanges the code with `code_verifier`
                 (PKCE), cryptographically verifies the id_token (RS256
                 against Google's JWKS, iss, aud, exp, email_verified, nonce),
                 creates or updates the user and **sets an HttpOnly+Secure+
                 SameSite=Lax cookie** carrying the application JWT — the
                 token is never placed in a query string.

The state JWT carries `nonce` and `code_verifier` signed by JWT_SECRET: it is
how we keep those values across the two HTTP requests without any server-side
storage (Google echoes the state back unchanged).
"""

import base64
import hashlib
import logging
import secrets
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import jwt as pyjwt
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import RedirectResponse

from app.config import (
    APP_URL,
    COOKIE_DOMAIN,
    ENVIRONMENT,
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REDIRECT_URI,
    GOOGLE_SCOPES,
    JWT_ALGORITHM,
    JWT_EXPIRATION_HOURS,
    JWT_SECRET,
    SCOPE_CALENDAR_APP_CREATED,
)
from app.dependencies import (
    get_oauth_token_repository,
    get_user_libraries_repository,
    get_user_repository,
)
from app.helpers.google_oauth_verifier import verify_google_id_token
from app.helpers.helper_service import create_token, generate_uuid, hash_password, now_iso
from app.helpers.helper_user_service import AUTH_COOKIE_NAME, get_current_user
from app.models.auth import GoogleMobileLoginRequest, TokenResponse
from app.models.user import UserResponse
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.user_libraries_repo import UserLibraryDb
from app.repositories.models.user_repo import (
    NewUserDb,
    NotificationSettingsSchemaDb,
    OAuthAccountSchemaDb,
    OAuthProvider,
)

_logger = logging.getLogger(__name__)

google_auth_router = APIRouter(prefix="/auth/google", tags=["auth-google"])

_GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"

_STATE_TTL_SECONDS = 600  # 10 min — plenty of time to complete the consent flow

_PURPOSE_LOGIN = "google_oauth_login"
_PURPOSE_REAUTH = "google_oauth_reauth"

_REAUTHORIZE_REDIRECT_URI = GOOGLE_REDIRECT_URI.replace("/callback", "/reauthorize-callback")


# ---------------------------------------------------------------------------
# PKCE + state helpers
# ---------------------------------------------------------------------------

def _pkce_pair() -> tuple[str, str]:
    """RFC 7636 §4.1-4.2: S256 PKCE."""
    verifier = secrets.token_urlsafe(64)  # 64 bytes → 86 chars (min 43, max 128)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _sign_flow_state(payload: dict) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        **payload,
        "iat": now,
        "exp": now + timedelta(seconds=_STATE_TTL_SECONDS),
    }
    return pyjwt.encode(claims, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _verify_flow_state(state_jwt: str, expected_purpose: str) -> dict:
    try:
        claims = pyjwt.decode(state_jwt, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(status_code=400, detail="OAuth session expired")
    except pyjwt.InvalidTokenError:
        raise HTTPException(status_code=400, detail="Invalid OAuth session")

    if claims.get("purpose") != expected_purpose:
        raise HTTPException(status_code=400, detail="Invalid OAuth session")

    return claims


# ---------------------------------------------------------------------------
# Auth cookie helpers
# ---------------------------------------------------------------------------

def _set_auth_cookie(response: Response, token: str) -> None:
    # Development: frontend on http://localhost:3000, API on http://localhost:8000.
    # Same-site (both localhost), plain HTTP → SameSite=Lax, no Secure, no Domain
    # attribute (browser scopes the cookie to the API host). COOKIE_DOMAIN from the
    # environment is ignored here on purpose: a stray value would break localhost.
    #
    # Testing/Production: frontend and API live on subdomains of the same parent
    # zone (e.g. boardgamehub.kranather.eu / api.kranather.eu). Scope the cookie
    # to the parent domain via COOKIE_DOMAIN, require Secure + SameSite=None so
    # Safari ITP and Chrome cross-site defaults accept it. CSRF is still blocked
    # at the CORS layer (allow_credentials + explicit origin allowlist).
    is_development = ENVIRONMENT == "development"
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=JWT_EXPIRATION_HOURS * 3600,
        httponly=True,
        secure=not is_development,
        samesite="lax" if is_development else "none",
        path="/",
        domain=None if is_development else COOKIE_DOMAIN,
    )


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

@google_auth_router.get("/login")
async def google_login():
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google OAuth not configured")

    nonce = secrets.token_urlsafe(24)
    code_verifier, code_challenge = _pkce_pair()

    state = _sign_flow_state({
        "purpose": _PURPOSE_LOGIN,
        "nonce": nonce,
        "cv": code_verifier,
    })

    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(GOOGLE_SCOPES),
        "access_type": "offline",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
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
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    if error:
        return RedirectResponse(url=f"{APP_URL}/auth?error=google_denied", status_code=302)

    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth parameters")

    flow = _verify_flow_state(state, expected_purpose=_PURPOSE_LOGIN)
    expected_nonce: str = flow["nonce"]
    code_verifier: str = flow["cv"]

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            _GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
                "code_verifier": code_verifier,
            },
        )

    if token_resp.status_code != 200:
        _logger.warning("Google token exchange failed: status=%s", token_resp.status_code)
        raise HTTPException(status_code=502, detail="Google authentication error")

    token_data = token_resp.json()

    id_token_raw = token_data.get("id_token")
    if not id_token_raw:
        _logger.warning("Google token response missing id_token")
        raise HTTPException(status_code=502, detail="Google authentication error")

    user_info = verify_google_id_token(id_token_raw, expected_nonce=expected_nonce)

    email: str = user_info["email"].lower().strip()
    granted_scopes: list[str] = token_data.get("scope", "").split()

    oauth_account = OAuthAccountSchemaDb(
        provider=OAuthProvider.GOOGLE,
        email=email,
        granted_scopes=granted_scopes,
    )

    existing_user = await users_repo.get_by_email(email)

    if existing_user:
        await users_repo.upsert_oauth_account(existing_user.id, oauth_account)
        user_id = existing_user.id
    else:
        raw_nickname = email.split("@")[0].replace(".", "").replace("_", "").replace("-", "")[:20]
        nickname = raw_nickname
        if await users_repo.get_by_nickname(nickname):
            nickname = f"{raw_nickname[:15]}_{secrets.token_hex(2)}"

        user_id = generate_uuid()
        new_user = NewUserDb(
            id=user_id,
            email=email,
            password_hash=hash_password(secrets.token_hex(32)),
            nickname=nickname,
            avatar_url=user_info.get("picture"),
            theme_preference="dark",
            bgg_username=None,
            created_at=now_iso(),
            is_email_verified=True,
            notification_settings=NotificationSettingsSchemaDb(
                email_enabled=True, in_app_enabled=True
            ),
            oauth_accounts=[oauth_account],
        )
        await users_repo.create(new_user)
        await user_libraries_repo.create(UserLibraryDb(user_id=user_id, games=[]))

    await _persist_google_tokens(oauth_tokens_repo, user_id, token_data)

    jwt_token = create_token(user_id, email)

    response = RedirectResponse(url=f"{APP_URL}/auth/google", status_code=302)
    _set_auth_cookie(response, jwt_token)
    return response


# ---------------------------------------------------------------------------
# Token persistence
# ---------------------------------------------------------------------------

async def _persist_google_tokens(
    oauth_tokens_repo: OAuthTokenRepository,
    user_id: uuid.UUID,
    token_data: dict,
) -> None:
    """Persist the refresh_token (and access_token cache) from a Google
    token exchange response.

    Google only returns a refresh_token when access_type=offline and the
    user explicitly re-consents (prompt=consent). If it is absent — e.g.
    the user already granted consent in the past and we forgot to save
    it — we keep whatever we have on file instead of overwriting it
    with nothing.
    """
    refresh_token = token_data.get("refresh_token")
    if not refresh_token:
        return

    access_token = token_data.get("access_token")
    expires_in = token_data.get("expires_in")
    access_token_exp = (
        datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))
        if expires_in else None
    )

    await oauth_tokens_repo.upsert(
        user_id=user_id,
        provider=OAuthProvider.GOOGLE.value,
        refresh_token=refresh_token,
        access_token=access_token,
        access_token_exp=access_token_exp,
    )


# ---------------------------------------------------------------------------
# Calendar capability helpers
# ---------------------------------------------------------------------------

def has_calendar_app_created(granted_scopes: list[str]) -> bool:
    """True when the user has granted calendar.app.created — the narrow
    scope that lets the app create and manage its own dedicated calendar
    (and nothing else)."""
    return SCOPE_CALENDAR_APP_CREATED in granted_scopes


# ---------------------------------------------------------------------------
# Incremental authorization
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Mobile login (Capacitor native Google Sign-In)
# ---------------------------------------------------------------------------

@google_auth_router.post("/mobile", response_model=TokenResponse)
async def google_login_mobile(
    payload: GoogleMobileLoginRequest,
    users_repo: UserRepository = Depends(get_user_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(get_user_libraries_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    """Login from the mobile app (Capacitor APK).

    The native client has obtained from Google Play Services:
      - id_token: JWT carrying the user identity
      - server_auth_code (optional): authorization code that the backend
        exchanges for a refresh_token -> enables backend-side offline access
        to Google Calendar (same model as the web /callback flow).

    Differences from the web /callback flow:
      - No state JWT, no PKCE, no nonce (the native plugin doesn't use them).
      - No HttpOnly cookie: the mobile client stores the JWT in localStorage
        and sends it as a Bearer token (same pattern as email/password login).
      - The code exchange uses the serverAuthCode returned by the Capacitor
        plugin (instead of the redirect-flow code), with an empty
        redirect_uri as required by Google for native flows.
    """
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google OAuth not configured")

    user_info = verify_google_id_token(payload.id_token, expected_nonce=None)

    email: str = user_info["email"].lower().strip()

    # If the client provided a serverAuthCode, exchange it for
    # access_token + refresh_token. Login still succeeds if the exchange
    # fails (e.g. the user denied the calendar scope): in that case we
    # only persist the identity, without scopes/refresh_token.
    granted_scopes: list[str] = []
    token_data: dict | None = None
    if payload.server_auth_code:
        async with httpx.AsyncClient(timeout=15.0) as client:
            token_resp = await client.post(
                _GOOGLE_TOKEN_URL,
                data={
                    "code": payload.server_auth_code,
                    "client_id": GOOGLE_CLIENT_ID,
                    "client_secret": GOOGLE_CLIENT_SECRET,
                    "grant_type": "authorization_code",
                    # For native Google Sign-In flows the redirect_uri in
                    # the code exchange must be an empty string.
                    "redirect_uri": "",
                },
            )
        if token_resp.status_code == 200:
            token_data = token_resp.json()
            granted_scopes = token_data.get("scope", "").split()
        else:
            _logger.warning(
                "Mobile serverAuthCode exchange failed: status=%s body=%s",
                token_resp.status_code, token_resp.text,
            )

    existing_user = await users_repo.get_by_email(email)

    if existing_user:
        # Merge scopes already granted via other flows (e.g. web) with the
        # ones obtained now from mobile. We don't want to lose a calendar
        # grant just because this session didn't request it.
        previous = next(
            (a for a in existing_user.oauth_accounts if a.provider.value == OAuthProvider.GOOGLE.value),
            None,
        )
        previous_scopes = previous.granted_scopes if previous else []
        merged_scopes = list(set(previous_scopes + granted_scopes))
        oauth_account = OAuthAccountSchemaDb(
            provider=OAuthProvider.GOOGLE,
            email=email,
            granted_scopes=merged_scopes,
        )
        await users_repo.upsert_oauth_account(existing_user.id, oauth_account)
        user_id = existing_user.id
        user_db = existing_user
    else:
        raw_nickname = email.split("@")[0].replace(".", "").replace("_", "").replace("-", "")[:20]
        nickname = raw_nickname
        if await users_repo.get_by_nickname(nickname):
            nickname = f"{raw_nickname[:15]}_{secrets.token_hex(2)}"

        user_id = generate_uuid()
        oauth_account = OAuthAccountSchemaDb(
            provider=OAuthProvider.GOOGLE,
            email=email,
            granted_scopes=granted_scopes,
        )
        new_user = NewUserDb(
            id=user_id,
            email=email,
            password_hash=hash_password(secrets.token_hex(32)),
            nickname=nickname,
            avatar_url=user_info.get("picture"),
            theme_preference="dark",
            bgg_username=None,
            created_at=now_iso(),
            is_email_verified=True,
            notification_settings=NotificationSettingsSchemaDb(
                email_enabled=True, in_app_enabled=True
            ),
            oauth_accounts=[oauth_account],
        )
        await users_repo.create(new_user)
        await user_libraries_repo.create(UserLibraryDb(user_id=user_id, games=[]))
        created = await users_repo.get_by_email(email)
        if created is None:
            raise HTTPException(status_code=500, detail="internal error during user creation")
        user_db = created

    if token_data:
        await _persist_google_tokens(oauth_tokens_repo, user_id, token_data)

    jwt_token = create_token(user_id, email)

    return TokenResponse(
        access_token=jwt_token,
        user=UserResponse(**user_db.model_dump(mode="json")),
    )


# ---------------------------------------------------------------------------
# Incremental authorization
# ---------------------------------------------------------------------------

@google_auth_router.get("/reauthorize")
async def google_reauthorize(
    current_user: UserResponse = Depends(get_current_user),
):
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google OAuth not configured")

    nonce = secrets.token_urlsafe(24)
    code_verifier, code_challenge = _pkce_pair()

    # user_id baked into the state so that in /reauthorize-callback we can
    # verify whoever completes the flow is the same user who started it.
    state = _sign_flow_state({
        "purpose": _PURPOSE_REAUTH,
        "nonce": nonce,
        "cv": code_verifier,
        "uid": str(current_user.id),
    })

    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": _REAUTHORIZE_REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPE_CALENDAR_APP_CREATED,
        "access_type": "offline",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "prompt": "consent",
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
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    if error:
        return RedirectResponse(url=f"{APP_URL}/settings?google_error=denied", status_code=302)

    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth parameters")

    flow = _verify_flow_state(state, expected_purpose=_PURPOSE_REAUTH)

    if flow.get("uid") != str(current_user.id):
        # State signed by us but for a different user than the one currently
        # logged in: someone is trying to have another user complete their flow.
        _logger.warning("Reauthorize state uid mismatch")
        raise HTTPException(status_code=400, detail="Invalid OAuth session")

    expected_nonce: str = flow["nonce"]
    code_verifier: str = flow["cv"]

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            _GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": _REAUTHORIZE_REDIRECT_URI,
                "grant_type": "authorization_code",
                "code_verifier": code_verifier,
            },
        )

    if token_resp.status_code != 200:
        _logger.warning("Google reauth token exchange failed: status=%s", token_resp.status_code)
        raise HTTPException(status_code=502, detail="Google authentication error")

    token_data = token_resp.json()

    # Verify the id_token here too: confirms the Google session still belongs
    # to the same user (same email) — extra defence against account swap.
    id_token_raw = token_data.get("id_token")
    if id_token_raw:
        user_info = verify_google_id_token(id_token_raw, expected_nonce=expected_nonce)
        if user_info["email"].lower().strip() != current_user.email.lower().strip():
            _logger.warning("Reauthorize id_token email mismatch")
            raise HTTPException(status_code=400, detail="Invalid OAuth session")

    granted_scopes: list[str] = token_data.get("scope", "").split()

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

    await _persist_google_tokens(oauth_tokens_repo, current_user.id, token_data)

    return RedirectResponse(url=f"{APP_URL}/settings?google_reauth=ok", status_code=302)
