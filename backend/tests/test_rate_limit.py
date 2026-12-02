"""Rate limits on login, register, resend-verification and direct-invite (F4-11)."""
import pytest

from app.helpers import rate_limit
from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN


@pytest.fixture
def clock(monkeypatch):
    """A clock the test moves by hand."""
    now = [1000.0]
    monkeypatch.setattr(rate_limit, "_now", lambda: now[0])
    return now


# --- the limiter itself -------------------------------------------------------

def test_rule_allows_up_to_the_limit_then_says_how_long_to_wait(clock):
    rule = rate_limit.Rule("t", limit=3, window_seconds=60)
    for _ in range(3):
        assert rule.retry_after("k") == 0
        rule.record("k")
        clock[0] += 10
    # first event at t=1000, now 1030: it leaves the window at 1060
    assert rule.retry_after("k") == 30
    assert rule.retry_after("other") == 0


def test_rule_forgets_events_after_the_window(clock):
    rule = rate_limit.Rule("t", limit=1, window_seconds=60)
    rule.record("k")
    assert rule.retry_after("k") > 0
    clock[0] += 61
    assert rule.retry_after("k") == 0


def test_rule_reset_clears_one_key(clock):
    rule = rate_limit.Rule("t", limit=1, window_seconds=60)
    rule.record("a")
    rule.record("b")
    rule.reset("a")
    assert rule.retry_after("a") == 0
    assert rule.retry_after("b") > 0


def test_rule_keeps_a_bounded_number_of_keys(clock, monkeypatch):
    monkeypatch.setattr(rate_limit, "MAX_KEYS", 3)
    rule = rate_limit.Rule("t", limit=1, window_seconds=60)
    for i in range(10):
        rule.record(f"k{i}")
    assert len(rule._events) <= 3
    # the oldest were dropped, the newest are still limited
    assert rule.retry_after("k9") > 0


# --- login --------------------------------------------------------------------

async def _bad_login(client, identifier="nobody"):
    return await client.post(
        "/api/auth/login", json={"identifier": identifier, "password": "wrong-password-1"}
    )


async def test_login_blocks_after_ten_failed_attempts_with_a_clear_message(client):
    for _ in range(10):
        assert (await _bad_login(client)).status_code == 401

    response = await _bad_login(client)

    assert response.status_code == 429
    assert "10 minutes" in response.json()["detail"]
    assert response.headers["Retry-After"] == "600"


async def test_login_blocks_even_the_right_password_while_limited(client, make_user):
    user = await make_user()
    for _ in range(10):
        await _bad_login(client, user.email)

    response = await client.post(
        "/api/auth/login", json={"identifier": user.email, "password": user.password}
    )

    assert response.status_code == 429


async def test_successful_logins_do_not_count(client, make_user):
    user = await make_user()
    for _ in range(15):
        response = await client.post(
            "/api/auth/login", json={"identifier": user.email, "password": user.password}
        )
        assert response.status_code == 200


async def test_login_limit_is_per_account_across_addresses(client, make_user):
    user = await make_user()
    # ten failures from "other addresses" against this account
    for _ in range(10):
        rate_limit.LOGIN_IDENTIFIER.record(user.email.lower())

    response = await client.post(
        "/api/auth/login", json={"identifier": user.email.upper(), "password": user.password}
    )

    assert response.status_code == 429
    # another account from the same address is not affected
    assert (await _bad_login(client, "someone-else")).status_code == 401


async def test_right_password_restarts_the_account_counter(client, make_user):
    user = await make_user()
    for _ in range(9):
        await _bad_login(client, user.email)
    ok = await client.post(
        "/api/auth/login", json={"identifier": user.email, "password": user.password}
    )
    assert ok.status_code == 200
    assert rate_limit.LOGIN_IDENTIFIER.retry_after(user.email.lower()) == 0


async def test_login_allowed_again_after_the_window(client, clock):
    for _ in range(10):
        await _bad_login(client)
    assert (await _bad_login(client)).status_code == 429

    clock[0] += 601

    assert (await _bad_login(client)).status_code == 401


# --- register, resend-verification --------------------------------------------

async def test_register_is_limited_per_address(client, sent_emails):
    for i in range(5):
        response = await client.post(
            "/api/auth/register",
            json={"email": f"rl{i}@{EMAIL_DOMAIN}", "password": DEFAULT_PASSWORD, "nickname": f"rl{i}user"},
        )
        assert response.status_code == 200, response.text

    response = await client.post(
        "/api/auth/register",
        json={"email": f"rl9@{EMAIL_DOMAIN}", "password": DEFAULT_PASSWORD, "nickname": "rl9user"},
    )

    assert response.status_code == 429
    assert "60 minutes" in response.json()["detail"]


async def test_resend_verification_is_limited_per_address(client, sent_emails):
    for _ in range(5):
        response = await client.post(
            "/api/auth/resend-verification", json={"email": f"nobody@{EMAIL_DOMAIN}"}
        )
        assert response.status_code == 200

    response = await client.post(
        "/api/auth/resend-verification", json={"email": f"nobody@{EMAIL_DOMAIN}"}
    )

    assert response.status_code == 429


# --- direct-invite ------------------------------------------------------------

async def test_direct_invite_is_limited_per_user(client, make_user):
    admin = await make_user()
    group = (
        await client.post("/api/playgroups/", json={"name": "RL group"}, headers=admin.headers)
    ).json()
    url = f"/api/playgroups/{group['id']}/direct-invite"

    for i in range(20):
        response = await client.post(url, json={"identifier": f"ghost{i}"}, headers=admin.headers)
        assert response.status_code == 200, response.text

    response = await client.post(url, json={"identifier": "ghost-last"}, headers=admin.headers)

    assert response.status_code == 429
    assert response.headers["Retry-After"]
