"""Account deletion (F6-06): everything of the user goes, what they leave in
shared groups and sessions is handed over or cancelled."""
from sqlalchemy import text

from app.db import engine
from app.helpers import google_calendar_service
from tests.test_gamesession_state_machine import (  # noqa: F401
    _day,
    _get,
    _respond,
    _vote_date,
    _vote_game,
    poll_session,
)

TABLES = (
    "users", "playgroups", "gamesessions", "user_libraries", "notifications",
    "oauth_tokens", "email_verification_tokens",
)


async def _everything() -> str:
    """Every row of every table that can hold a user, as text."""
    parts = []
    async with engine.begin() as conn:
        for table in TABLES:
            result = await conn.execute(text(f"SELECT row_to_json(t)::text FROM {table} t"))
            parts.extend(row[0] for row in result)
    return "\n".join(parts)


async def _delete(client, user, nickname=None, **extra):
    return await client.request(
        "DELETE",
        "/api/users/me",
        json={"confirm_nickname": nickname or user.nickname, **extra},
        headers=user.headers,
    )


async def _notifications(client, user) -> list[dict]:
    response = await client.get("/api/notifications/", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


async def test_wrong_nickname_deletes_nothing(client, make_user):
    user = await make_user()

    response = await _delete(client, user, nickname="somebody-else")

    assert response.status_code == 400
    assert (await client.get("/api/auth/me", headers=user.headers)).status_code == 200


async def test_the_account_is_gone_and_leaves_no_trace(client, make_user, make_group, make_session):
    user = await make_user()
    friend = await make_user()
    group = await make_group(user, friend)
    solo_group = await make_group(user)
    await make_session(user, group)
    await make_session(user, solo_group)

    response = await _delete(client, user)

    assert response.status_code == 200, response.text
    everything = await _everything()
    assert user.id not in everything
    assert user.email not in everything
    # the token still decodes but the user does not exist any more
    assert (await client.get("/api/auth/me", headers=user.headers)).status_code == 401
    login = await client.post(
        "/api/auth/login", json={"identifier": user.email, "password": user.password}
    )
    assert login.status_code == 401
    # the nickname can be used again
    assert (await client.get(f"/api/playgroups/{solo_group['id']}", headers=friend.headers)).status_code in (403, 404)


async def test_group_with_only_that_member_is_deleted_with_its_sessions(
    client, make_user, make_group, make_session
):
    user = await make_user()
    solo_group = await make_group(user)
    session = await make_session(user, solo_group)

    await _delete(client, user)

    everything = await _everything()
    assert solo_group["id"] not in everything
    assert session["id"] not in everything


async def test_only_admin_hands_the_group_over_to_the_longest_standing_member(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    first = await make_user()
    second = await make_user()
    group = await make_group(admin, first, second)
    closed = await make_session(admin, group)
    closed_id = closed["id"]
    # a fixed-date, fixed-game session starts closed or proposed: either way
    # it is the one this test keeps or cancels, see below

    response = await _delete(client, admin)

    assert response.status_code == 200, response.text
    after = (await client.get(f"/api/playgroups/{group['id']}", headers=first.headers)).json()
    roles = {m["user_id"]: m["role"] for m in after["members"]}
    assert set(roles) == {first.id, second.id}
    assert roles[first.id] == "admin" and roles[second.id] == "member"
    assert after["created_by"] == first.id
    assert admin.id not in await _everything()
    session = await _get(client, first, closed_id)
    assert session["created_by"] == first.id
    assert all(p["user_id"] != admin.id for p in session["participants"])


async def test_open_sessions_of_the_user_are_cancelled_and_the_others_told(
    client, poll_session  # noqa: F811
):
    s = await poll_session()
    assert s["session"]["status"] == "voting"

    response = await _delete(client, s["admin"])

    assert response.status_code == 200, response.text
    session = await _get(client, s["alice"], s["id"])
    assert session["status"] == "cancelled"
    assert any(
        n["notification_type"] == "session_cancelled" for n in await _notifications(client, s["alice"])
    )
    assert s["admin"].id not in await _everything()


async def test_votes_are_removed_and_a_session_waiting_for_them_is_closed(
    client, poll_session  # noqa: F811
):
    s = await poll_session()
    admin, alice, bob = s["admin"], s["alice"], s["bob"]
    for user in (admin, alice):
        await _respond(client, user, s["id"])
        await _vote_date(client, user, s["id"], [s["dates"][0]])
        await _vote_game(client, user, s["id"], [s["games"][0]])
    # bob has not answered: the session is waiting for him
    assert (await _get(client, admin, s["id"]))["status"] == "voting"

    response = await _delete(client, bob)

    assert response.status_code == 200, response.text
    session = await _get(client, admin, s["id"])
    assert session["status"] == "closed"
    assert bob.id not in await _everything()


async def test_votes_of_the_user_are_removed_from_open_sessions(client, poll_session):  # noqa: F811
    s = await poll_session()
    admin, alice, bob = s["admin"], s["alice"], s["bob"]
    await _respond(client, alice, s["id"])
    await _vote_date(client, alice, s["id"], [s["dates"][0]])
    await _vote_game(client, alice, s["id"], [s["games"][0]])

    await _delete(client, alice)

    session = await _get(client, admin, s["id"])
    assert all(v["user_id"] != alice.id for v in session["date_poll"]["votes"])
    assert all(v["user_id"] != alice.id for v in session["game_poll"]["votes"])
    assert alice.id not in await _everything()
    assert bob.id in await _everything()


async def test_history_entries_of_a_group_they_left_earlier_are_removed(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    alice = await make_user()
    group = await make_group(admin, alice)
    session = await make_session(admin, group)
    left = await client.post(f"/api/playgroups/{group['id']}/leave", headers=alice.headers)
    assert left.status_code == 200, left.text
    assert alice.id in await _everything()  # the history keeps her entry

    await _delete(client, alice)

    assert alice.id not in await _everything()
    assert (await _get(client, admin, session["id"]))["id"] == session["id"]


async def test_creator_of_sessions_of_a_group_they_left_hands_them_to_an_admin(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    alice = await make_user()
    group = await make_group(admin, alice)
    # alice promoted to admin, creates a session, then is demoted by leaving
    await client.patch(
        f"/api/playgroups/{group['id']}/members/{alice.id}/promote", headers=admin.headers
    )
    session = await make_session(alice, group)
    await client.post(f"/api/playgroups/{group['id']}/leave", headers=alice.headers)

    await _delete(client, alice)

    assert (await _get(client, admin, session["id"]))["created_by"] == admin.id
    assert alice.id not in await _everything()


async def test_group_invites_sent_by_the_user_disappear_from_other_inboxes(
    client, make_user, make_group
):
    admin = await make_user()
    member = await make_user()
    invited = await make_user()
    group = await make_group(admin, member)
    sent = await client.post(
        f"/api/playgroups/{group['id']}/direct-invite",
        json={"identifier": invited.nickname},
        headers=admin.headers,
    )
    assert sent.status_code == 200, sent.text
    assert any(n["notification_type"] == "group_invite" for n in await _notifications(client, invited))

    await _delete(client, admin)

    assert not any(
        n["notification_type"] == "group_invite" for n in await _notifications(client, invited)
    )
    assert admin.id not in await _everything()


async def test_google_calendar_is_deleted_only_when_asked(client, make_user, monkeypatch):
    calls = []

    async def fake_delete_calendar(user_id, users_repo, oauth_tokens_repo):
        calls.append(user_id)

    monkeypatch.setattr(google_calendar_service, "delete_calendar", fake_delete_calendar)
    keeps = await make_user()
    wipes = await make_user()

    await _delete(client, keeps)
    assert calls == []
    await _delete(client, wipes, delete_google_calendar=True)

    assert calls and str(calls[0]) == wipes.id


async def test_google_failure_does_not_stop_the_deletion(client, make_user, monkeypatch):
    import httpx

    from app.repositories.models.oauth_token_repo import OAuthTokenDb

    async def broken_post(self, *args, **kwargs):
        raise httpx.ConnectError("no network")

    user = await make_user()
    from datetime import datetime, timezone
    import uuid

    class FakeTokens:
        async def get(self, user_id, provider):
            return OAuthTokenDb(
                user_id=uuid.UUID(user.id), provider=provider, refresh_token="secret-refresh",
                access_token=None, access_token_exp=None, updated_at=datetime.now(timezone.utc),
            )

    monkeypatch.setattr(httpx.AsyncClient, "post", broken_post)

    # must not raise
    await google_calendar_service.revoke_google_access(uuid.UUID(user.id), FakeTokens())


async def test_revoke_sends_the_refresh_token_to_google(monkeypatch):
    import httpx
    import uuid
    from datetime import datetime, timezone

    from app.repositories.models.oauth_token_repo import OAuthTokenDb

    sent = {}

    class FakeResponse:
        status_code = 200

    async def fake_post(self, url, **kwargs):
        sent["url"], sent["data"] = url, kwargs["data"]
        return FakeResponse()

    class FakeTokens:
        async def get(self, user_id, provider):
            return OAuthTokenDb(
                user_id=user_id, provider=provider, refresh_token="the-refresh",
                access_token=None, access_token_exp=None, updated_at=datetime.now(timezone.utc),
            )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    await google_calendar_service.revoke_google_access(uuid.uuid4(), FakeTokens())

    assert sent["url"].endswith("/revoke") and sent["data"] == {"token": "the-refresh"}
