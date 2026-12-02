"""Google Calendar push integration.

One calendar per user — created on-demand (lazy) the first time we need
to write an event for that user. The app only ever touches calendars it
created itself because the OAuth scope we request is
`calendar.app.created`.

Design notes:

* Stateless module. Repositories are passed in by callers (routers set
  them up via Depends and hand them to BackgroundTasks).
* All functions are best-effort. Calendar sync must never break a user
  request: transient HTTP errors are logged and swallowed, fatal ones
  (401/403) flip the user's local scope/token state so the frontend
  surfaces a re-authorize CTA at the next refresh.
* httpx is used directly (same style as the OAuth flow in
  google_auth_router.py) — no google-api-python-client dependency.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

import httpx

from app.config import (
    APP_URL,
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    SCOPE_CALENDAR_APP_CREATED,
)
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.game_session_repo import (
    GameSessionParticipantState,
    GameSessionState,
)
from app.repositories.models.user_repo import (
    OAuthAccountSchemaDb,
    OAuthProvider,
    UserDb,
    UserUpdateDb,
)


_logger = logging.getLogger(__name__)


_TOKEN_URL = "https://oauth2.googleapis.com/token"
_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
_CAL_BASE = "https://www.googleapis.com/calendar/v3"
_DEFAULT_TIMEZONE = "UTC"
_EVENT_DURATION = timedelta(hours=3)
_PLACEHOLDER_OFFSET = timedelta(days=7)
_ACCESS_TOKEN_LEEWAY = timedelta(seconds=60)

# Google palette IDs (colorId) picked to roughly match the frontend chips
# in frontend/src/index.css — proposed=blue, voting=yellow, closed=green.
SESSION_STATE_COLOR: dict[GameSessionState, str] = {
    GameSessionState.PROPOSED:  "7",  # Peacock
    GameSessionState.VOTING:    "5",  # Banana
    GameSessionState.TIE_BREAK: "6",  # Tangerine
    GameSessionState.CLOSED:    "2",  # Sage
}

_EXT_SESSION_KEY = "bgh_session_id"
_EXT_PLACEHOLDER_KEY = "bgh_placeholder"


def _event_id(session_id: uuid.UUID) -> str:
    """Deterministic Google event id for a BGH session.

    Google accepts lowercase a-v plus 0-9, length 5-1024 — `bgh` + a UUID
    hex (32 chars of 0-9 / a-f) fits cleanly. Using a deterministic id
    instead of searching by `privateExtendedProperty` eliminates the
    eventual-consistency race where a freshly-created event is not yet
    indexed when a follow-up delete/patch fires in the same second."""
    return f"bgh{session_id.hex}"


class CalendarNotAuthorized(Exception):
    """Raised when we have no usable refresh token for a user. Callers
    should treat this as a signal to stop attempting Google API calls
    until the user re-authorizes."""


# ---------------------------------------------------------------------------
# Scope / token bookkeeping
# ---------------------------------------------------------------------------

async def _strip_calendar_scope(user: UserDb, users_repo: UserRepository) -> None:
    """Remove the calendar scope from the user's google oauth_account so
    the frontend disables the Google Calendar settings panel until the
    user re-authorizes."""
    google_acc = next(
        (a for a in user.oauth_accounts if a.provider == OAuthProvider.GOOGLE),
        None,
    )
    if not google_acc:
        return
    remaining = [s for s in google_acc.granted_scopes if s != SCOPE_CALENDAR_APP_CREATED]
    if len(remaining) == len(google_acc.granted_scopes):
        return
    await users_repo.upsert_oauth_account(
        user.id,
        OAuthAccountSchemaDb(
            provider=google_acc.provider,
            email=google_acc.email,
            granted_scopes=remaining,
        ),
    )


def _log_api_failure(
    operation: str,
    user_id: uuid.UUID,
    resp: httpx.Response,
    session_id: uuid.UUID | None = None,
) -> None:
    """A Google Calendar call answered with an unexpected error status."""
    logger_extra: dict = {"Response": resp.text[:500]}
    if session_id is not None:
        logger_extra["SessionId"] = str(session_id)
    _logger.warning(
        "Google Calendar %(Operation)s failed for user %(TargetUserId)s: HTTP %(StatusCode)d",
        {"Operation": operation, "TargetUserId": str(user_id), "StatusCode": resp.status_code},
        extra=logger_extra,
    )


async def _invalidate_credentials(
    user: UserDb,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> None:
    """Refresh token is no longer usable (401/invalid_grant). Drop the
    stored token and revoke the local scope."""
    _logger.warning(
        "Google Calendar disconnected for user %(TargetUserId)s: credentials no longer valid",
        {"TargetUserId": str(user.id)},
    )
    await oauth_tokens_repo.delete(user.id, OAuthProvider.GOOGLE.value)
    await _strip_calendar_scope(user, users_repo)


async def _get_access_token(
    user: UserDb,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> str:
    """Return a valid access token for the user, refreshing with the
    stored refresh_token when necessary."""
    tok = await oauth_tokens_repo.get(user.id, OAuthProvider.GOOGLE.value)
    if tok is None:
        raise CalendarNotAuthorized(f"no oauth_tokens row for user {user.id}")

    now = datetime.now(timezone.utc)
    if (
        tok.access_token
        and tok.access_token_exp
        and tok.access_token_exp > now + _ACCESS_TOKEN_LEEWAY
    ):
        return tok.access_token

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "refresh_token": tok.refresh_token,
                "grant_type": "refresh_token",
            },
        )

    if resp.status_code == 400 or resp.status_code == 401:
        # invalid_grant — refresh token revoked or expired.
        _logger.info(
            "Google refresh token rejected for user %(TargetUserId)s: HTTP %(StatusCode)d",
            {"TargetUserId": str(user.id), "StatusCode": resp.status_code},
        )
        await _invalidate_credentials(user, users_repo, oauth_tokens_repo)
        raise CalendarNotAuthorized("refresh_token rejected")

    resp.raise_for_status()
    payload = resp.json()

    access_token = payload["access_token"]
    expires_in = int(payload.get("expires_in", 3600))
    new_exp = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    # refresh_token is almost never rotated by Google, but respect it if it is.
    new_refresh = payload.get("refresh_token") or tok.refresh_token
    await oauth_tokens_repo.upsert(
        user_id=user.id,
        provider=OAuthProvider.GOOGLE.value,
        refresh_token=new_refresh,
        access_token=access_token,
        access_token_exp=new_exp,
    )
    return access_token


# ---------------------------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------------------------

async def _api(
    method: str,
    url: str,
    access_token: str,
    *,
    json: dict | None = None,
    params: dict | None = None,
) -> httpx.Response | None:
    """Thin httpx wrapper. Returns the Response on success (2xx/404) or
    None when the caller should treat the call as a non-fatal miss."""
    headers = {"Authorization": f"Bearer {access_token}"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.request(method, url, headers=headers, json=json, params=params)
    except httpx.HTTPError as exc:
        # not the URL: it contains the calendar id
        _logger.warning(
            "Google Calendar transport error on %(Method)s: %(Error)s",
            {"Method": method, "Error": f"{type(exc).__name__}: {exc}"},
        )
        return None
    return resp


# ---------------------------------------------------------------------------
# Calendar CRUD
# ---------------------------------------------------------------------------

async def ensure_calendar(
    user: UserDb,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> str | None:
    """Return the Google calendar id for this user, creating it if
    missing. Returns None when the user is not authorized."""
    if user.google_calendar_id:
        return user.google_calendar_id

    try:
        token = await _get_access_token(user, users_repo, oauth_tokens_repo)
    except CalendarNotAuthorized:
        return None

    resp = await _api(
        "POST",
        f"{_CAL_BASE}/calendars",
        token,
        json={
            "summary": user.google_calendar_name or "BoardGameHub - Sessions",
            "timeZone": _DEFAULT_TIMEZONE,
        },
    )
    if resp is None:
        return None
    if resp.status_code == 401:
        await _invalidate_credentials(user, users_repo, oauth_tokens_repo)
        return None
    if resp.status_code == 403:
        _logger.info(
            "Google Calendar creation forbidden for user %(TargetUserId)s: calendar scope removed",
            {"TargetUserId": str(user.id)},
        )
        await _strip_calendar_scope(user, users_repo)
        return None
    if resp.status_code >= 400:
        _log_api_failure("calendar creation", user.id, resp)
        return None

    calendar_id = resp.json().get("id")
    if not calendar_id:
        return None

    await users_repo.update(user.id, UserUpdateDb(google_calendar_id=calendar_id))
    return calendar_id


async def rename_calendar(
    user_id: uuid.UUID,
    new_name: str,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> None:
    """PATCH the calendar summary. No-op when no calendar exists yet
    (the new name will be used when the calendar is eventually created)."""
    user = await users_repo.get_by_id(user_id)
    if not user or not user.google_calendar_id:
        return
    try:
        token = await _get_access_token(user, users_repo, oauth_tokens_repo)
    except CalendarNotAuthorized:
        return

    resp = await _api(
        "PATCH",
        f"{_CAL_BASE}/calendars/{user.google_calendar_id}",
        token,
        json={"summary": new_name},
    )
    if resp is None:
        return
    if resp.status_code == 404:
        # Calendar was deleted on Google's side. Forget it locally so a
        # subsequent event push will recreate it.
        await users_repo.update(user.id, UserUpdateDb(google_calendar_id=None))
        return
    if resp.status_code == 401:
        await _invalidate_credentials(user, users_repo, oauth_tokens_repo)
    elif resp.status_code >= 400:
        _log_api_failure("calendar rename", user.id, resp)


async def delete_calendar(
    user_id: uuid.UUID,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> None:
    user = await users_repo.get_by_id(user_id)
    if not user or not user.google_calendar_id:
        return
    try:
        token = await _get_access_token(user, users_repo, oauth_tokens_repo)
    except CalendarNotAuthorized:
        # Credentials gone — just forget the local id, there's nothing
        # to delete remotely that we can touch.
        await users_repo.update(user.id, UserUpdateDb(google_calendar_id=None))
        return

    resp = await _api(
        "DELETE",
        f"{_CAL_BASE}/calendars/{user.google_calendar_id}",
        token,
    )
    # For 2xx, 404, or even transient errors we still clear the local id
    # so the user can recreate the calendar without being stuck on a
    # stale reference.
    await users_repo.update(user.id, UserUpdateDb(google_calendar_id=None))

    if resp is not None and resp.status_code == 401:
        await _invalidate_credentials(user, users_repo, oauth_tokens_repo)


async def revoke_google_access(
    user_id: uuid.UUID,
    oauth_tokens_repo: OAuthTokenRepository,
) -> None:
    """Tell Google the app's access is no longer wanted (account deletion,
    F6-06). Best effort: any failure is logged and the deletion goes on. The
    stored token is deleted by the caller."""
    stored = await oauth_tokens_repo.get(user_id, OAuthProvider.GOOGLE.value)
    if stored is None:
        return
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(_REVOKE_URL, data={"token": stored.refresh_token})
    except httpx.HTTPError as exc:
        _logger.warning(
            "Google token revoke failed: %(Error)s", {"Error": type(exc).__name__}
        )
        return
    if resp.status_code != 200:
        _logger.warning(
            "Google token revoke answered HTTP %(StatusCode)d", {"StatusCode": resp.status_code}
        )


# ---------------------------------------------------------------------------
# Event payload builder
# ---------------------------------------------------------------------------

def _session_start(session) -> tuple[datetime | None, bool]:
    """Return (start_datetime, is_placeholder). Placeholder flag means
    no real date was found and the caller should use a +7d all-day block."""
    if session.status == GameSessionState.CLOSED and session.final_date:
        return session.final_date, False
    start = session.fixed_date
    if start is None and session.date_poll and session.date_poll.options:
        start = min(o.date for o in session.date_poll.options)
    if start is None:
        return None, True
    return start, False


def _normalize_tz(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _build_event_body(
    session,
    group_name: str,
    game_name: str | None,
    participants_accepted: int,
) -> dict:
    status = session.status
    state_label = status.value.capitalize() if hasattr(status, "value") else str(status)

    session_url = f"{APP_URL}/sessions/{session.id}" if APP_URL else ""

    summary = f"{group_name} — {game_name or 'Game Session (TBD)'}"
    description_lines = [
        f"Group: {group_name}",
        f"Game: {game_name}" if game_name else "Game: TBD",
        f"Status: {state_label}",
        f"Players: {participants_accepted}",
    ]
    if session_url:
        description_lines.append(f"Open in BoardGameHub: {session_url}")
    description = "\n".join(description_lines)

    ext = {_EXT_SESSION_KEY: str(session.id)}

    start_dt, is_placeholder = _session_start(session)
    if is_placeholder or start_dt is None:
        placeholder_date = (datetime.now(timezone.utc) + _PLACEHOLDER_OFFSET).date()
        body: dict = {
            "summary": summary,
            "description": description,
            "start": {"date": placeholder_date.isoformat()},
            "end":   {"date": (placeholder_date + timedelta(days=1)).isoformat()},
            "status": "tentative",
            "extendedProperties": {"private": {**ext, _EXT_PLACEHOLDER_KEY: "1"}},
        }
    else:
        start_dt = _normalize_tz(start_dt)
        end_dt = start_dt + _EVENT_DURATION
        ics_status = "confirmed" if status == GameSessionState.CLOSED else "tentative"
        body = {
            "summary": summary,
            "description": description,
            "start": {"dateTime": start_dt.isoformat(), "timeZone": _DEFAULT_TIMEZONE},
            "end":   {"dateTime": end_dt.isoformat(),   "timeZone": _DEFAULT_TIMEZONE},
            "status": ics_status,
            "extendedProperties": {"private": ext},
        }

    if session_url:
        body["source"] = {"title": "BoardGameHub", "url": session_url}

    color = SESSION_STATE_COLOR.get(status)
    if color:
        body["colorId"] = color

    return body


# ---------------------------------------------------------------------------
# Event CRUD
# ---------------------------------------------------------------------------

async def upsert_event(
    user_id: uuid.UUID,
    session,
    group_name: str,
    game_name: str | None,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> None:
    """Create or update the Google Calendar event for `session` on
    `user_id`'s dedicated calendar. Silent no-op when the integration
    is disabled, the scope is missing, or credentials are gone."""
    user = await users_repo.get_by_id(user_id)
    if not user or not user.google_calendar_integration_enabled:
        return

    google_acc = next(
        (a for a in user.oauth_accounts if a.provider == OAuthProvider.GOOGLE),
        None,
    )
    if not google_acc or SCOPE_CALENDAR_APP_CREATED not in google_acc.granted_scopes:
        return

    if session.status == GameSessionState.CANCELLED:
        await delete_event(user_id, session.id, users_repo, oauth_tokens_repo)
        return

    calendar_id = await ensure_calendar(user, users_repo, oauth_tokens_repo)
    if not calendar_id:
        return

    # ensure_calendar may have updated the user — re-fetch only if it
    # wrote a new id, otherwise keep the copy we already have.
    if user.google_calendar_id != calendar_id:
        user = await users_repo.get_by_id(user_id) or user

    try:
        token = await _get_access_token(user, users_repo, oauth_tokens_repo)
    except CalendarNotAuthorized:
        return

    accepted_count = sum(
        1 for p in session.participants
        if p.status == GameSessionParticipantState.ACCEPTED
    )
    body = _build_event_body(session, group_name, game_name, accepted_count)
    event_id = _event_id(session.id)

    # Try insert with our deterministic id first. If it already exists
    # (409) fall through to PATCH. Skipping the search-based lookup avoids
    # the Google indexer race on extendedProperties.
    resp = await _api(
        "POST",
        f"{_CAL_BASE}/calendars/{calendar_id}/events",
        token,
        json={**body, "id": event_id},
    )
    if resp is not None and resp.status_code == 409:
        resp = await _api(
            "PATCH",
            f"{_CAL_BASE}/calendars/{calendar_id}/events/{event_id}",
            token,
            json=body,
        )

    if resp is None:
        return
    if resp.status_code == 401:
        await _invalidate_credentials(user, users_repo, oauth_tokens_repo)
    elif resp.status_code == 403:
        await _strip_calendar_scope(user, users_repo)
    elif resp.status_code == 404:
        # Calendar vanished server-side — reset local pointer so the
        # next reconcile recreates it.
        await users_repo.update(user.id, UserUpdateDb(google_calendar_id=None))
    elif resp.status_code >= 400:
        _log_api_failure("event upsert", user.id, resp, session.id)


async def delete_event(
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> None:
    user = await users_repo.get_by_id(user_id)
    if not user or not user.google_calendar_id:
        return
    google_acc = next(
        (a for a in user.oauth_accounts if a.provider == OAuthProvider.GOOGLE),
        None,
    )
    if not google_acc or SCOPE_CALENDAR_APP_CREATED not in google_acc.granted_scopes:
        return
    try:
        token = await _get_access_token(user, users_repo, oauth_tokens_repo)
    except CalendarNotAuthorized:
        return

    event_id = _event_id(session_id)
    resp = await _api(
        "DELETE",
        f"{_CAL_BASE}/calendars/{user.google_calendar_id}/events/{event_id}",
        token,
    )
    if resp is None:
        return
    if resp.status_code == 401:
        await _invalidate_credentials(user, users_repo, oauth_tokens_repo)
    elif resp.status_code >= 400 and resp.status_code not in (404, 410):
        _log_api_failure("event delete", user.id, resp, session_id)


async def delete_all_past_events(
    user_id: uuid.UUID,
    users_repo: UserRepository,
    oauth_tokens_repo: OAuthTokenRepository,
) -> int:
    """Delete every event on the user's dedicated calendar whose end
    time is in the past. Returns how many events were deleted."""
    user = await users_repo.get_by_id(user_id)
    if not user or not user.google_calendar_id:
        return 0
    try:
        token = await _get_access_token(user, users_repo, oauth_tokens_repo)
    except CalendarNotAuthorized:
        return 0

    now = datetime.now(timezone.utc)
    deleted = 0
    page_token: str | None = None
    while True:
        params: dict = {
            "timeMax": now.isoformat().replace("+00:00", "Z"),
            "showDeleted": "false",
            "singleEvents": "true",
            "maxResults": "250",
        }
        if page_token:
            params["pageToken"] = page_token

        resp = await _api(
            "GET",
            f"{_CAL_BASE}/calendars/{user.google_calendar_id}/events",
            token,
            params=params,
        )
        if resp is None:
            break
        if resp.status_code == 401:
            await _invalidate_credentials(user, users_repo, oauth_tokens_repo)
            break
        if resp.status_code >= 400:
            _log_api_failure("events list", user.id, resp)
            break

        data = resp.json()
        for item in data.get("items", []):
            event_id = item.get("id")
            if not event_id:
                continue
            del_resp = await _api(
                "DELETE",
                f"{_CAL_BASE}/calendars/{user.google_calendar_id}/events/{event_id}",
                token,
            )
            if del_resp is not None and (200 <= del_resp.status_code < 300 or del_resp.status_code in (404, 410)):
                deleted += 1

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    return deleted
