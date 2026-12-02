"""Responses carry the profile of the people in them (F4-08), read in one
query, so the frontend needs no GET /users/{id} for each member."""
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import event

from app.db import engine


class QueryCounter:
    """Counts the SELECTs on one table made while it is in use."""

    def __init__(self, table: str):
        self.table = table
        self.count = 0
        self._pattern = re.compile(rf"\bFROM {table}\b", re.IGNORECASE)

    def _before(self, conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT") and self._pattern.search(statement):
            self.count += 1

    def __enter__(self):
        event.listen(engine.sync_engine, "before_cursor_execute", self._before)
        return self

    def __exit__(self, *exc):
        event.remove(engine.sync_engine, "before_cursor_execute", self._before)


async def _set_profile(client, user, **fields):
    response = await client.patch("/api/users/me", json=fields, headers=user.headers)
    assert response.status_code == 200, response.text


# --- groups -----------------------------------------------------------------------------

async def test_group_members_carry_nickname_avatar_and_colour(client, make_user, make_group):
    admin = await make_user()
    alice = await make_user()
    await _set_profile(client, alice, avatar_url="https://img.example/alice.png", preferred_color="#111111")
    group = await make_group(admin, alice)

    response = await client.get(f"/api/playgroups/{group['id']}", headers=admin.headers)

    members = {m["user_id"]: m for m in response.json()["members"]}
    assert members[admin.id]["nickname"] == admin.nickname
    assert members[alice.id]["nickname"] == alice.nickname
    assert members[alice.id]["avatar_url"] == "https://img.example/alice.png"
    assert members[alice.id]["color"] == "#111111"  # the global colour, the group has none


async def test_the_colour_of_the_group_wins_over_the_global_one(client, make_user, make_group):
    admin = await make_user()
    alice = await make_user()
    await _set_profile(client, alice, preferred_color="#111111")
    group = await make_group(admin, alice)
    changed = await client.patch(
        f"/api/playgroups/{group['id']}/members/me/color",
        json={"preferred_color": "#222222"},
        headers=alice.headers,
    )
    assert changed.status_code == 200, changed.text

    for response in (
        await client.get(f"/api/playgroups/{group['id']}", headers=admin.headers),
        changed,
    ):
        alice_entry = next(m for m in response.json()["members"] if m["user_id"] == alice.id)
        assert alice_entry["color"] == "#222222"
        assert alice_entry["preferred_color"] == "#222222"


async def test_group_list_reads_all_the_profiles_in_one_query(client, make_user, make_group):
    admin = await make_user()
    friends = [await make_user() for _ in range(4)]
    await make_group(admin, *friends)
    await make_group(admin, *friends[:2])

    with QueryCounter("users") as counter:
        response = await client.get("/api/playgroups/", headers=admin.headers)

    assert response.status_code == 200
    assert all(m["nickname"] for g in response.json() for m in g["members"])
    # one for the current user (authentication), one for every profile
    assert counter.count <= 2


# --- sessions ---------------------------------------------------------------------------

async def test_session_participants_carry_their_profile(client, make_user, make_group, make_session):
    admin = await make_user()
    alice = await make_user()
    await _set_profile(client, alice, avatar_url="https://img.example/a.png", preferred_color="#333333")
    group = await make_group(admin, alice)
    session = await make_session(admin, group)

    response = await client.get(f"/api/gamesessions/{session['id']}", headers=admin.headers)

    people = {p["user_id"]: p for p in response.json()["participants"]}
    assert people[alice.id]["nickname"] == alice.nickname
    assert people[alice.id]["avatar_url"] == "https://img.example/a.png"
    assert people[alice.id]["color"] == "#333333"
    assert people[admin.id]["nickname"] == admin.nickname


async def test_session_list_reads_all_the_profiles_in_one_query(client, make_user, make_group, make_session):
    admin = await make_user()
    friends = [await make_user() for _ in range(4)]
    group = await make_group(admin, *friends)
    for _ in range(3):
        await make_session(admin, group)

    with QueryCounter("users") as counter:
        response = await client.get("/api/gamesessions/", headers=admin.headers)

    assert response.status_code == 200
    sessions = response.json()
    assert len(sessions) == 3
    assert all(p["nickname"] for s in sessions for p in s["participants"])
    assert counter.count <= 2


async def test_session_created_now_is_enriched_too(client, make_user, make_group, make_session):
    admin = await make_user()
    alice = await make_user()
    group = await make_group(admin, alice)

    session = await make_session(admin, group)

    assert {p["nickname"] for p in session["participants"]} == {admin.nickname, alice.nickname}


# --- available-games and the ICS feed ---------------------------------------------------

async def test_available_games_reads_the_members_in_one_query(client, make_user, make_group, make_boardgame):
    admin = await make_user()
    friends = [await make_user() for _ in range(4)]
    group = await make_group(admin, *friends)
    await make_boardgame(admin)

    with QueryCounter("users") as counter:
        response = await client.get(
            f"/api/gamesessions/available-games/{group['id']}", headers=admin.headers
        )

    assert response.status_code == 200
    assert counter.count <= 2


async def test_ics_feed_reads_the_games_in_one_query(client, make_user, make_group, make_session):
    admin = await make_user()
    group = await make_group(admin)
    for _ in range(4):
        await make_session(
            admin, group, fixed_date=(datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
        )
    token = (await client.post("/api/users/me/calendar-token", headers=admin.headers)).json()["calendar_token"]

    with QueryCounter("boardgames") as counter:
        response = await client.get("/api/calendars/feed.ics", params={"token": token})

    assert response.status_code == 200, response.text
    assert response.text.count("BEGIN:VEVENT") == 4
    assert counter.count == 1
