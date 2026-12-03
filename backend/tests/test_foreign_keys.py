"""Foreign keys (F4-14) and the migration that adds them."""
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

PREVIOUS_REVISION = "0a1b2c3d4e5f"

# constraint -> (table, ON DELETE as PostgreSQL stores it: c = CASCADE, a = NO ACTION)
EXPECTED = {
    "fk_gamesessions_play_group_id": ("gamesessions", "c"),
    "fk_gamesessions_created_by": ("gamesessions", "a"),
    "fk_gamesessions_fixed_boardgame_id": ("gamesessions", "a"),
    "fk_gamesessions_final_boardgame_id": ("gamesessions", "a"),
    "fk_notifications_user_id": ("notifications", "c"),
    "fk_user_libraries_user_id": ("user_libraries", "c"),
    "fk_playgroups_created_by": ("playgroups", "a"),
}


async def _insert_user(conn) -> str:
    user_id = str(uuid.uuid4())
    await conn.execute(
        text(
            "INSERT INTO users (id, email, nickname, password_hash, theme_preference, "
            "is_email_verified, created_at, oauth_accounts) "
            "VALUES (:id, :email, :nickname, 'x', 'dark', true, :now, '[]'::jsonb)"
        ),
        {"id": user_id, "email": f"{user_id}@example.com", "nickname": f"u{user_id[:8]}",
         "now": datetime.now(timezone.utc)},
    )
    return user_id


async def _insert_group(conn, created_by: str) -> str:
    group_id = str(uuid.uuid4())
    # before F6-01a the members and invitations were two JSONB columns
    has_lists = (await conn.execute(text(
        "SELECT count(*) FROM information_schema.columns "
        "WHERE table_name = 'playgroups' AND column_name = 'members'"
    ))).scalar()
    columns, values = ("id, name, created_by, created_at", ":id, 'g', :by, :now")
    if has_lists:
        columns += ", members, invitations"
        values += ", '[]'::jsonb, '[]'::jsonb"
    await conn.execute(
        text(f"INSERT INTO playgroups ({columns}) VALUES ({values})"),
        {"id": group_id, "by": created_by, "now": datetime.now(timezone.utc)},
    )
    return group_id


async def _insert_session(conn, group_id: str, created_by: str) -> str:
    session_id = str(uuid.uuid4())
    # before F6-01b the participants were a JSONB column
    has_list = (await conn.execute(text(
        "SELECT count(*) FROM information_schema.columns "
        "WHERE table_name = 'gamesessions' AND column_name = 'participants'"
    ))).scalar()
    columns = "id, play_group_id, created_by, created_at, status, date_selection_type, game_selection_type"
    values = ":id, :group, :by, :now, 'PROPOSED', 'FIXED', 'FIXED'"
    if has_list:
        columns += ", participants"
        values += ", '[]'::jsonb"
    await conn.execute(
        text(f"INSERT INTO gamesessions ({columns}) VALUES ({values})"),
        {"id": session_id, "group": group_id, "by": created_by, "now": datetime.now(timezone.utc)},
    )
    return session_id


async def _count(conn, table: str, row_id: str, column: str = "id") -> int:
    return (await conn.execute(
        text(f"SELECT count(*) FROM {table} WHERE {column} = :id"), {"id": row_id}
    )).scalar_one()


# --- the schema ---------------------------------------------------------------------------

async def test_the_constraints_exist_with_the_expected_delete_rules(client):
    async with engine.connect() as conn:
        rows = (await conn.execute(text(
            "SELECT conname, conrelid::regclass::text, confdeltype FROM pg_constraint "
            "WHERE contype = 'f' AND conname LIKE 'fk\\_%'"
        ))).all()
    # confdeltype is a "char" column: the driver may give bytes
    found = {
        name: (table, rule.decode() if isinstance(rule, bytes) else rule)
        for name, table, rule in rows
    }
    for name, expected in EXPECTED.items():
        assert found.get(name) == expected, name


async def test_a_session_cannot_point_at_a_group_that_does_not_exist(client, make_user):
    user = await make_user()
    with pytest.raises(IntegrityError):
        async with engine.begin() as conn:
            await _insert_session(conn, str(uuid.uuid4()), user.id)


async def test_a_notification_cannot_point_at_a_user_that_does_not_exist(client):
    with pytest.raises(IntegrityError):
        async with engine.begin() as conn:
            await conn.execute(text(
                "INSERT INTO notifications (id, user_id, notification_type, title, message, read, created_at) "
                "VALUES (:id, :user, 'SESSION_INVITE', 't', 'm', false, :now)"
            ), {"id": str(uuid.uuid4()), "user": str(uuid.uuid4()), "now": datetime.now(timezone.utc)})


# --- what happens on delete -----------------------------------------------------------------

async def test_deleting_a_group_deletes_its_sessions(client):
    async with engine.begin() as conn:
        user = await _insert_user(conn)
        group = await _insert_group(conn, user)
        session = await _insert_session(conn, group, user)

    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM playgroups WHERE id = :id"), {"id": group})

    async with engine.connect() as conn:
        assert await _count(conn, "gamesessions", session) == 0


async def test_deleting_a_user_deletes_their_notifications_and_library(client):
    async with engine.begin() as conn:
        user = await _insert_user(conn)
        await conn.execute(text(
            "INSERT INTO notifications (id, user_id, notification_type, title, message, read, created_at) "
            "VALUES (:id, :user, 'SESSION_INVITE', 't', 'm', false, :now)"
        ), {"id": str(uuid.uuid4()), "user": user, "now": datetime.now(timezone.utc)})
        await conn.execute(text("INSERT INTO user_libraries (user_id, games) VALUES (:u, '[]'::jsonb)"), {"u": user})

    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user})

    async with engine.connect() as conn:
        assert await _count(conn, "notifications", user, "user_id") == 0
        assert await _count(conn, "user_libraries", user, "user_id") == 0


async def test_a_user_who_created_a_group_cannot_be_deleted_under_it(client):
    async with engine.begin() as conn:
        user = await _insert_user(conn)
        await _insert_group(conn, user)

    with pytest.raises(IntegrityError):
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user})


# --- the account deletion still works -----------------------------------------------------

async def test_account_deletion_hands_over_a_session_its_creator_is_no_longer_in(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    friend = await make_user()
    group = await make_group(admin, friend)
    session = await make_session(admin, group)
    # the creator is normally a participant; here he is not
    async with engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM session_participants WHERE gamesession_id = :id AND user_id = :u"),
            {"id": session["id"], "u": admin.id},
        )

    response = await client.request(
        "DELETE", "/api/users/me", json={"confirm_nickname": admin.nickname}, headers=admin.headers
    )

    assert response.status_code == 200, response.text
    async with engine.connect() as conn:
        creator = (await conn.execute(
            text("SELECT created_by FROM gamesessions WHERE id = :id"), {"id": session["id"]}
        )).scalar_one()
    assert str(creator) == friend.id


# --- the migration --------------------------------------------------------------------------

def _alembic(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
    )


async def _reset_pool() -> None:
    await engine.dispose()


@pytest.fixture
async def without_foreign_keys():
    """The database one revision back, then back at head, whatever happens."""
    await _reset_pool()
    result = _alembic("downgrade", PREVIOUS_REVISION)
    assert result.returncode == 0, result.stderr
    try:
        yield engine
    finally:
        await _reset_pool()
        async with engine.begin() as conn:
            for table in ("notifications", "gamesessions", "playgroups", "user_libraries", "users"):
                await conn.execute(text(f"DELETE FROM {table}"))
        result = _alembic("upgrade", "head")
        await _reset_pool()
        assert result.returncode == 0, result.stderr


async def _constraints() -> set[str]:
    async with engine.connect() as conn:
        return set((await conn.execute(text(
            "SELECT conname FROM pg_constraint WHERE contype = 'f' AND conname LIKE 'fk\\_%'"
        ))).scalars())


async def test_downgrade_removes_the_foreign_keys(without_foreign_keys):
    assert await _constraints() == set()


async def test_upgrade_adds_the_foreign_keys_when_the_data_is_clean(without_foreign_keys):
    async with without_foreign_keys.begin() as conn:
        user = await _insert_user(conn)
        group = await _insert_group(conn, user)
        await _insert_session(conn, group, user)

    result = _alembic("upgrade", "head")
    await _reset_pool()

    assert result.returncode == 0, result.stderr
    # at head there are also the ones of later migrations (users.preferred_group_id, F4-17)
    assert set(EXPECTED) <= await _constraints()


async def test_upgrade_refuses_orphans_and_changes_nothing(without_foreign_keys):
    orphan_group = str(uuid.uuid4())
    async with without_foreign_keys.begin() as conn:
        user = await _insert_user(conn)
        # a session of a group that does not exist, and a notification of a user that does not
        await _insert_session(conn, orphan_group, user)
        await conn.execute(text(
            "INSERT INTO notifications (id, user_id, notification_type, title, message, read, created_at) "
            "VALUES (:id, :user, 'SESSION_INVITE', 't', 'm', false, :now)"
        ), {"id": str(uuid.uuid4()), "user": str(uuid.uuid4()), "now": datetime.now(timezone.utc)})

    result = _alembic("upgrade", "head")
    await _reset_pool()

    assert result.returncode != 0
    assert "gamesessions.play_group_id: 1" in result.stderr
    assert "notifications.user_id: 1" in result.stderr
    assert "Nothing was changed" in result.stderr
    assert orphan_group not in result.stderr and user not in result.stderr  # no ids in CI logs
    assert await _constraints() == set()
