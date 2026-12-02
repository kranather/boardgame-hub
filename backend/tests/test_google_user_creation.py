"""Account creation on the first Google sign-in, web and mobile (F4-10).

Regression: the nickname came from the email without checking the nickname
rules ("mario+test" has a "+", "ab" is too short) and a second collision was
not handled; the code was written twice, in the web and in the mobile flow.
"""
import pytest

from app.api import google_auth_router
from app.helpers import google_user
from app.helpers.helper_service import is_valid_nickname
from tests.conftest import EMAIL_DOMAIN


@pytest.mark.parametrize(
    "email, expected",
    [
        ("mario.rossi@" + EMAIL_DOMAIN, "mariorossi"),
        ("mario+test@" + EMAIL_DOMAIN, "mariotest"),
        ("a_b-c@" + EMAIL_DOMAIN, "abc"),
        ("ab@" + EMAIL_DOMAIN, "abuser"),
        ("a@" + EMAIL_DOMAIN, "auser"),
        ("+.-@" + EMAIL_DOMAIN, "user"),
        ("a" * 40 + "@" + EMAIL_DOMAIN, "a" * 20),
    ],
)
def test_nickname_base_is_always_valid(email, expected):
    assert google_user.nickname_base(email) == expected
    assert is_valid_nickname(expected)


class FakeUsers:
    """Only get_by_nickname: the nicknames in `taken` exist (any case)."""

    def __init__(self, taken):
        self.taken = {t.lower() for t in taken}
        self.asked = []

    async def get_by_nickname(self, nickname):
        self.asked.append(nickname)
        return object() if nickname.lower() in self.taken else None


async def test_free_nickname_is_used_as_it_is():
    nick = await google_user.generate_unique_nickname("mario@" + EMAIL_DOMAIN, FakeUsers([]))
    assert nick == "mario"


async def test_taken_nickname_gets_a_suffix():
    nick = await google_user.generate_unique_nickname("mario@" + EMAIL_DOMAIN, FakeUsers(["Mario"]))
    assert nick.startswith("mario_") and is_valid_nickname(nick)


async def test_several_collisions_in_a_row_still_find_a_nickname(monkeypatch):
    suffixes = iter(["aaaa", "bbbb", "cccc", "dddd"])
    monkeypatch.setattr(google_user.secrets, "token_hex", lambda n: next(suffixes))
    users = FakeUsers(["mario", "mario_aaaa", "mario_bbbb", "mario_cccc"])

    nick = await google_user.generate_unique_nickname("mario@" + EMAIL_DOMAIN, users)

    assert nick == "mario_dddd"


async def test_long_local_part_with_collisions_stays_valid():
    local = "x" * 40
    users = FakeUsers([local[:20]])
    nick = await google_user.generate_unique_nickname(f"{local}@{EMAIL_DOMAIN}", users)
    assert is_valid_nickname(nick) and nick.startswith("x" * 15 + "_")


async def test_gives_up_with_an_error_when_nothing_is_free():
    class Everything(FakeUsers):
        async def get_by_nickname(self, nickname):
            return object()

    with pytest.raises(RuntimeError):
        await google_user.generate_unique_nickname("mario@" + EMAIL_DOMAIN, Everything([]))


# --- through the two endpoints --------------------------------------------------

@pytest.fixture
def google_identity(monkeypatch):
    """Makes the Google id_token resolve to the email in identity['email']."""
    identity = {"email": "mario+test@" + EMAIL_DOMAIN}
    monkeypatch.setattr(google_auth_router, "GOOGLE_CLIENT_ID", "client-id")
    monkeypatch.setattr(
        google_auth_router,
        "verify_google_id_token",
        lambda token, expected_nonce=None: {"email": identity["email"], "picture": None},
    )
    return identity


async def test_mobile_login_creates_a_user_with_a_valid_nickname(client, google_identity):
    response = await client.post("/api/auth/google/mobile", json={"id_token": "x"})

    assert response.status_code == 200, response.text
    user = response.json()["user"]
    assert user["nickname"] == "mariotest"
    assert is_valid_nickname(user["nickname"])


async def test_mobile_login_with_a_taken_nickname_and_short_email(client, make_user, google_identity):
    await make_user(nickname="abuser")
    google_identity["email"] = "ab@" + EMAIL_DOMAIN

    response = await client.post("/api/auth/google/mobile", json={"id_token": "x"})

    assert response.status_code == 200, response.text
    nickname = response.json()["user"]["nickname"]
    assert nickname.startswith("abuser_") and is_valid_nickname(nickname)


async def test_web_callback_creates_the_same_user(client, monkeypatch, google_identity):
    class FakeResponse:
        status_code = 200

        @staticmethod
        def json():
            return {"id_token": "x", "scope": "openid email"}

    class FakeHttpClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(google_auth_router.httpx, "AsyncClient", FakeHttpClient)
    state = google_auth_router._sign_flow_state(
        {"purpose": google_auth_router._PURPOSE_LOGIN, "nonce": "n", "cv": "v"}
    )

    response = await client.get(
        "/api/auth/google/callback", params={"code": "c", "state": state}
    )
    assert response.status_code == 302, response.text

    # the new account can be used: its token is in the cookie
    cookie = response.headers["set-cookie"].split(";")[0]
    token = cookie.split("=", 1)[1]
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200, me.text
    assert me.json()["nickname"] == "mariotest"
