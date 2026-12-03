"""Members and invitations of a group as tables (F6-01a), and the migration
that moves them out of the two JSONB columns."""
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
from tests.test_foreign_keys import _insert_group, _insert_user

PREVIOUS_REVISION = "8d9e0f1a2b3c"


def _alembic(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
    )


# --- the schema ---------------------------------------------------------------------------

async def test_a_group_takes_its_members_and_invitations_with_it(client):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        other = await _insert_user(conn)
        group = await _insert_group(conn, owner)
        await conn.execute(text(
            "INSERT INTO playgroup_members (playgroup_id, user_id, role, joined_at) "
            "VALUES (:g, :u, 'admin', now())"
        ), {"g": group, "u": owner})
        await conn.execute(text(
            "INSERT INTO playgroup_invitations (id, playgroup_id, code, created_by, created_at, used) "
            "VALUES (gen_random_uuid(), :g, 'ABCD1234', :u, now(), false)"
        ), {"g": group, "u": owner})
        await conn.execute(text("DELETE FROM playgroups WHERE id = :g"), {"g": group})
        members = (await conn.execute(text("SELECT count(*) FROM playgroup_members WHERE playgroup_id = :g"), {"g": group})).scalar()
        invitations = (await conn.execute(text("SELECT count(*) FROM playgroup_invitations WHERE playgroup_id = :g"), {"g": group})).scalar()
        await conn.execute(text("DELETE FROM users WHERE id IN (:a, :b)"), {"a": owner, "b": other})
    assert (members, invitations) == (0, 0)


async def test_a_member_is_in_a_group_once_and_has_a_known_role(client):
    async with engine.connect() as conn:
        owner = await _insert_user(conn)
        group = await _insert_group(conn, owner)
        await conn.commit()
    insert = text(
        "INSERT INTO playgroup_members (playgroup_id, user_id, role, joined_at) VALUES (:g, :u, :r, now())"
    )
    async with engine.connect() as conn:
        await conn.execute(insert, {"g": group, "u": owner, "r": "admin"})
        with pytest.raises(IntegrityError):
            await conn.execute(insert, {"g": group, "u": owner, "r": "member"})
        await conn.rollback()
        with pytest.raises(IntegrityError):
            await conn.execute(insert, {"g": group, "u": owner, "r": "boss"})
        await conn.rollback()
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM playgroups WHERE id = :g"), {"g": group})
        await conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": owner})


async def test_a_deleted_user_leaves_the_invitation_they_used_unused_by_nobody(client):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        joiner = await _insert_user(conn)
        group = await _insert_group(conn, owner)
        invitation = str(uuid.uuid4())
        await conn.execute(text(
            "INSERT INTO playgroup_invitations (id, playgroup_id, code, created_by, created_at, used, used_by) "
            "VALUES (:i, :g, 'ABCD1234', :o, now(), true, :j)"
        ), {"i": invitation, "g": group, "o": owner, "j": joiner})
        await conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": joiner})
        row = (await conn.execute(text(
            "SELECT used, used_by FROM playgroup_invitations WHERE id = :i"
        ), {"i": invitation})).one()
        await conn.execute(text("DELETE FROM playgroups WHERE id = :g"), {"g": group})
        await conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": owner})
    assert tuple(row) == (True, None)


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


async def _legacy_group(conn, owner: str, members: list, invitations: list) -> str:
    group = await _insert_group(conn, owner)
    await conn.execute(
        text("UPDATE playgroups SET members = CAST(:m AS jsonb), invitations = CAST(:i AS jsonb) WHERE id = :g"),
        {"m": json.dumps(members), "i": json.dumps(invitations), "g": group},
    )
    return group


async def test_upgrade_moves_the_lists_into_the_tables_and_skips_deleted_users(one_revision_back):
    async with engine.begin() as conn:
        admin = await _insert_user(conn)
        member = await _insert_user(conn)
        joiner = await _insert_user(conn)
        ghost = str(uuid.uuid4())  # a user that no longer exists
        invitation_open, invitation_used, invitation_ghost = (str(uuid.uuid4()) for _ in range(3))
        group = await _legacy_group(
            conn, admin,
            members=[
                {"user_id": admin, "role": "admin", "joined_at": "2029-01-01T10:00:00.123456+00:00"},
                {"user_id": member, "role": "member", "joined_at": "2029-01-02T10:00:00Z", "preferred_color": "#ff0000"},
                {"user_id": ghost, "role": "member", "joined_at": "2029-01-03T10:00:00Z"},
            ],
            invitations=[
                {"id": invitation_open, "code": "OPEN0001", "created_by": admin,
                 "created_at": "2029-01-01T11:00:00+00:00", "used": False},
                {"id": invitation_used, "code": "USED0001", "created_by": admin,
                 "created_at": "2029-01-01T12:00:00+00:00", "used": True, "used_by": joiner},
                {"id": invitation_ghost, "code": "GHOST001", "created_by": ghost,
                 "created_at": "2029-01-01T13:00:00+00:00", "used": False},
            ],
        )

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    assert "1 member(s) and 1 invitation(s)" in result.stderr  # counted, no ids
    async with engine.connect() as conn:
        members = (await conn.execute(text(
            "SELECT user_id::text, role, joined_at, preferred_color FROM playgroup_members "
            "WHERE playgroup_id = :g ORDER BY joined_at"
        ), {"g": group})).all()
        invitations = (await conn.execute(text(
            "SELECT id::text, code, used, used_by::text, created_at FROM playgroup_invitations "
            "WHERE playgroup_id = :g ORDER BY created_at"
        ), {"g": group})).all()
        columns = (await conn.execute(text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'playgroups' AND column_name IN ('members', 'invitations')"
        ))).all()
    assert [tuple(m[:2]) + (m[3],) for m in members] == [(admin, "admin", None), (member, "member", "#ff0000")]
    assert members[0][2] == datetime(2029, 1, 1, 10, 0, 0, 123456, tzinfo=timezone.utc)
    assert [(i[0], i[1], i[2], i[3]) for i in invitations] == [
        (invitation_open, "OPEN0001", False, None),
        (invitation_used, "USED0001", True, joiner),
    ]
    assert columns == []  # the JSONB lists are gone


async def test_downgrade_gives_back_lists_the_old_code_reads(one_revision_back):
    async with engine.begin() as conn:
        admin = await _insert_user(conn)
        member = await _insert_user(conn)
        invitation = str(uuid.uuid4())
        group = await _legacy_group(
            conn, admin,
            members=[
                {"user_id": admin, "role": "admin", "joined_at": "2029-01-01T10:00:00+00:00"},
                {"user_id": member, "role": "member", "joined_at": "2029-01-02T10:00:00+00:00", "preferred_color": "#00ff00"},
            ],
            invitations=[
                {"id": invitation, "code": "OPEN0001", "created_by": admin,
                 "created_at": "2029-01-01T11:00:00+00:00", "used": False, "used_by": None},
            ],
        )
    assert _alembic("upgrade", "head").returncode == 0
    await engine.dispose()

    result = _alembic("downgrade", PREVIOUS_REVISION)
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    async with engine.connect() as conn:
        members, invitations = (await conn.execute(text(
            "SELECT members, invitations FROM playgroups WHERE id = :g"
        ), {"g": group})).one()
    assert [(m["user_id"], m["role"], m.get("preferred_color")) for m in members] == [
        (admin, "admin", None), (member, "member", "#00ff00"),
    ]
    assert members[0]["joined_at"].startswith("2029-01-01T10:00:00")
    assert invitations[0]["id"] == invitation and invitations[0]["code"] == "OPEN0001"
    assert invitations[0]["used"] is False and invitations[0]["used_by"] is None
