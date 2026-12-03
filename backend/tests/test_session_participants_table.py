"""The participants of a session as a table (F6-01b), and the migration that
moves them out of the JSONB column."""
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db import engine
from tests.conftest import BACKEND_DIR
from tests.test_foreign_keys import _insert_group, _insert_session, _insert_user

PREVIOUS_REVISION = "0f1a2b3c4d5e"


def _alembic(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
    )


# --- through the API ------------------------------------------------------------------------

async def test_the_participants_keep_the_order_of_the_group(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    bob = await make_user()
    cy = await make_user()
    group = await make_group(admin, bob, cy)

    # invited in another order: the list follows the members of the group
    session = await make_session(admin, group, invited_user_ids=[cy.id, bob.id])
    again = await client.get(f"/api/gamesessions/{session['id']}", headers=admin.headers)

    expected = [(admin.id, "accepted"), (bob.id, "pending"), (cy.id, "pending")]
    assert [(p["user_id"], p["status"]) for p in session["participants"]] == expected
    assert [(p["user_id"], p["status"]) for p in again.json()["participants"]] == expected


async def test_a_user_sees_the_sessions_they_are_in_and_not_the_others(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    bob = await make_user()
    left_out = await make_user()
    group = await make_group(admin, bob, left_out)
    session = await make_session(admin, group, invited_user_ids=[admin.id, bob.id])

    seen = await client.get("/api/gamesessions/", headers=bob.headers)
    not_seen = await client.get("/api/gamesessions/", headers=left_out.headers)

    assert [s["id"] for s in seen.json()] == [session["id"]]
    assert not_seen.json() == []


# --- the schema ---------------------------------------------------------------------------

async def test_a_participant_is_in_a_session_once_with_a_known_status(client):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        group = await _insert_group(conn, owner)
        session = await _insert_session(conn, group, owner)
    insert = text(
        "INSERT INTO session_participants (gamesession_id, user_id, position, status) "
        "VALUES (:s, :u, :p, :st)"
    )
    async with engine.connect() as conn:
        await conn.execute(insert, {"s": session, "u": owner, "p": 0, "st": "accepted"})
        with pytest.raises(IntegrityError):
            await conn.execute(insert, {"s": session, "u": owner, "p": 1, "st": "pending"})
        await conn.rollback()
        with pytest.raises(IntegrityError):
            await conn.execute(insert, {"s": session, "u": owner, "p": 0, "st": "maybe"})
        await conn.rollback()


async def test_a_deleted_session_takes_its_participants_with_it(client):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        group = await _insert_group(conn, owner)
        session = await _insert_session(conn, group, owner)
        await conn.execute(text(
            "INSERT INTO session_participants (gamesession_id, user_id, position, status) "
            "VALUES (:s, :u, 0, 'accepted')"
        ), {"s": session, "u": owner})
        await conn.execute(text("DELETE FROM gamesessions WHERE id = :s"), {"s": session})
        left = (await conn.execute(text(
            "SELECT count(*) FROM session_participants WHERE gamesession_id = :s"
        ), {"s": session})).scalar()
    assert left == 0


# --- the migration ------------------------------------------------------------------------

@pytest.fixture
async def one_revision_back():
    await engine.dispose()
    result = _alembic("downgrade", PREVIOUS_REVISION)
    assert result.returncode == 0, result.stderr
    try:
        yield
    finally:
        await engine.dispose()
        async with engine.begin() as conn:
            for table in ("gamesessions", "playgroups", "users"):
                await conn.execute(text(f"DELETE FROM {table}"))
        result = _alembic("upgrade", "head")
        await engine.dispose()
        assert result.returncode == 0, result.stderr


async def _legacy_session(conn, owner: str, participants: list) -> str:
    group = await _insert_group(conn, owner)
    session = await _insert_session(conn, group, owner)
    await conn.execute(
        text("UPDATE gamesessions SET participants = CAST(:p AS jsonb) WHERE id = :s"),
        {"p": json.dumps(participants), "s": session},
    )
    return session


async def test_upgrade_moves_the_list_into_the_table_in_order_and_skips_deleted_users(one_revision_back):
    async with engine.begin() as conn:
        creator = await _insert_user(conn)
        bob = await _insert_user(conn)
        cy = await _insert_user(conn)
        ghost = str(uuid.uuid4())  # a user that no longer exists
        session = await _legacy_session(conn, creator, [
            {"user_id": creator, "status": "accepted", "responded_at": "2029-01-01T10:00:00.123456+00:00"},
            {"user_id": cy, "status": "declined", "responded_at": "2029-01-02T10:00:00Z"},
            {"user_id": ghost, "status": "pending", "responded_at": None},
            {"user_id": bob, "status": "pending"},
        ])

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    assert "1 participant(s)" in result.stderr  # counted, no ids
    async with engine.connect() as conn:
        rows = (await conn.execute(text(
            "SELECT user_id::text, status, responded_at FROM session_participants "
            "WHERE gamesession_id = :s ORDER BY position"
        ), {"s": session})).all()
        column = (await conn.execute(text(
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_name = 'gamesessions' AND column_name = 'participants'"
        ))).scalar()
    assert [(r[0], r[1]) for r in rows] == [(creator, "accepted"), (cy, "declined"), (bob, "pending")]
    assert rows[0][2] == datetime(2029, 1, 1, 10, 0, 0, 123456, tzinfo=timezone.utc)
    assert rows[2][2] is None
    assert column == 0  # the JSONB list is gone


async def test_downgrade_gives_back_the_list_the_old_code_reads(one_revision_back):
    async with engine.begin() as conn:
        creator = await _insert_user(conn)
        bob = await _insert_user(conn)
        session = await _legacy_session(conn, creator, [
            {"user_id": creator, "status": "accepted", "responded_at": "2029-01-01T10:00:00+00:00"},
            {"user_id": bob, "status": "pending", "responded_at": None},
        ])
    assert _alembic("upgrade", "head").returncode == 0
    await engine.dispose()

    result = _alembic("downgrade", PREVIOUS_REVISION)
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    async with engine.connect() as conn:
        participants = (await conn.execute(text(
            "SELECT participants FROM gamesessions WHERE id = :s"
        ), {"s": session})).scalar_one()
    assert [(p["user_id"], p["status"]) for p in participants] == [(creator, "accepted"), (bob, "pending")]
    assert participants[0]["responded_at"].startswith("2029-01-01T10:00:00")
    assert participants[1]["responded_at"] is None
