"""Session lifetime, renewal, "sign out of all devices" and the Google
consent screen (F5-10)."""
import urllib.parse
from datetime import datetime, timedelta, timezone

import jwt

from app.api import google_auth_router
from app.config import JWT_ALGORITHM, JWT_SECRET
from app.helpers import helper_service
from app.helpers.helper_user_service import CSRF_HEADER, CSRF_HEADER_VALUE


def _claims(token: str) -> dict:
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])


def _days_left(token: str) -> float:
    exp = datetime.fromtimestamp(_claims(token)["exp"], tz=timezone.utc)
    return (exp - datetime.now(timezone.utc)) / timedelta(days=1)


# --- lifetime -------------------------------------------------------------------------------

async def test_a_login_lasts_30_days_and_carries_the_version(client, make_user):
    user = await make_user()

    assert 29.9 < _days_left(user.token) <= 30
    assert _claims(user.token)["ver"] == 0


def test_the_lifetime_is_configurable(monkeypatch):
    import uuid

    monkeypatch.setattr(helper_service, "SESSION_DAYS", 7)
    token = helper_service.create_token(uuid.uuid4(), "x@example.com", 0)
    assert 6.9 < _days_left(token) <= 7


# --- renewal --------------------------------------------------------------------------------

async def test_refresh_gives_a_new_token_that_works(client, make_user):
    user = await make_user()
    old_iat = _claims(user.token)["iat"]

    response = await client.post("/api/auth/refresh", headers=user.headers)

    assert response.status_code == 200, response.text
    new = response.json()["access_token"]
    assert _claims(new)["iat"] >= old_iat and _days_left(new) > 29.9
    assert response.json()["user"]["id"] == user.id
    assert "set-cookie" not in response.headers  # a Bearer login gets no cookie
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {new}"})
    assert me.status_code == 200


async def test_refresh_with_the_cookie_renews_the_cookie(client, make_user):
    user = await make_user()

    response = await client.post(
        "/api/auth/refresh",
        headers={"Cookie": f"auth_token={user.token}", CSRF_HEADER: CSRF_HEADER_VALUE},
    )

    assert response.status_code == 200, response.text
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("auth_token=") and "HttpOnly" in cookie
    assert "Max-Age=2592000" in cookie  # 30 days


async def test_refresh_needs_a_valid_session(client):
    assert (await client.post("/api/auth/refresh")).status_code == 401


# --- sign out of all devices ----------------------------------------------------------------

async def test_sign_out_everywhere_invalidates_every_token(client, make_user):
    user = await make_user()
    second_device = (await client.post("/api/auth/refresh", headers=user.headers)).json()["access_token"]

    response = await client.post("/api/auth/logout-all", headers=user.headers)

    assert response.status_code == 200, response.text
    assert "auth_token=" in response.headers.get("set-cookie", "")  # cleared
    for token in (user.token, second_device):
        me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 401 and me.json()["detail"] == "Session revoked"

    # a new login works, with the new version
    login = await client.post("/api/auth/login", json={"identifier": user.email, "password": user.password})
    assert login.status_code == 200
    assert _claims(login.json()["access_token"])["ver"] == 1
    assert (await client.get("/api/auth/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"})).status_code == 200


async def test_a_token_from_before_the_version_still_works(client, make_user):
    """Tokens issued before this change have no `ver`: they count as 0, so
    nobody is logged out by the deploy."""
    user = await make_user()
    claims = _claims(user.token)
    claims.pop("ver")
    old = jwt.encode(claims, JWT_SECRET, algorithm=JWT_ALGORITHM)

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {old}"})

    assert me.status_code == 200


# --- the Google consent screen --------------------------------------------------------------

async def _google_params(client, monkeypatch, path: str, headers=None) -> dict:
    monkeypatch.setattr(google_auth_router, "GOOGLE_CLIENT_ID", "client-id")
    response = await client.get(path, headers=headers or {})
    assert response.status_code in (302, 307), response.text
    return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(response.headers["location"]).query))


async def test_the_login_asks_for_consent_only_when_google_needs_it(client, monkeypatch):
    params = await _google_params(client, monkeypatch, "/api/auth/google/login")

    assert params["prompt"] == "select_account"  # not "consent" at every login
    assert params["access_type"] == "offline"  # the refresh token, the first time


async def test_reconnecting_the_calendar_still_asks_for_consent(client, make_user, monkeypatch):
    user = await make_user()
    params = await _google_params(client, monkeypatch, "/api/auth/google/reauthorize", user.headers)

    assert params["prompt"] == "consent"


# --- the web keeps its session in the cookie only (F5-10) ------------------------------------

COOKIE_MODE = {"X-Auth-Mode": "cookie"}


async def test_web_login_sets_the_cookie_and_does_not_hand_out_the_token(client, make_user):
    user = await make_user()

    response = await client.post(
        "/api/auth/login",
        json={"identifier": user.email, "password": user.password},
        headers=COOKIE_MODE,
    )

    assert response.status_code == 200, response.text
    assert response.json()["access_token"] is None
    assert response.json()["user"]["id"] == user.id
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("auth_token=") and "HttpOnly" in cookie
    # the cookie alone is a session
    token = cookie.split("auth_token=", 1)[1].split(";", 1)[0]
    me = await client.get("/api/auth/me", headers={"Cookie": f"auth_token={token}"})
    assert me.status_code == 200 and me.json()["id"] == user.id


async def test_login_without_the_header_still_answers_with_the_token(client, make_user):
    """The app (and a page loaded before the change) keep the Bearer flow."""
    user = await make_user()

    response = await client.post("/api/auth/login", json={"identifier": user.email, "password": user.password})

    assert response.json()["access_token"]
    assert "set-cookie" not in response.headers


async def test_refresh_moves_a_bearer_session_to_the_cookie(client, make_user):
    """A page with a token in localStorage (logged in before the change) asks
    for the cookie with its token: it gets the cookie and no new token."""
    user = await make_user()

    response = await client.post("/api/auth/refresh", headers={**user.headers, **COOKIE_MODE})

    assert response.status_code == 200, response.text
    assert response.json()["access_token"] is None
    assert "auth_token=" in response.headers["set-cookie"]
