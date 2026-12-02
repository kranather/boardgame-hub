"""Indexes on sessions and notifications (F4-16), and the migration."""
import os
import subprocess
import sys
import uuid

import pytest
from sqlalchemy import text

from app.db import engine
from tests.conftest import BACKEND_DIR

PREVIOUS_REVISION = "2d3e4f5a6b7c"

NEW = {
    "ix_gamesessions_play_group_id": ("gamesessions", "(play_group_id)"),
    "ix_gamesessions_status_deadline": ("gamesessions", "(status, deadline)"),
    "ix_notifications_user_id_created_at": ("notifications", "(user_id, created_at DESC)"),
}


async def _indexes():
    async with engine.connect() as conn:
        rows = (await conn.execute(text(
            "SELECT c.relname, t.relname, i.indisvalid, pg_get_indexdef(i.indexrelid) "
            "FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
            "JOIN pg_class t ON t.oid = i.indrelid "
            "WHERE t.relname IN ('gamesessions', 'notifications')"
        ))).all()
    return {name: (table, valid, definition) for name, table, valid, definition in rows}


async def test_the_new_indexes_exist_valid_and_with_the_right_columns(client):
    found = await _indexes()

    for name, (table, columns) in NEW.items():
        found_table, valid, definition = found[name]
        assert found_table == table and valid, name
        assert columns in definition, definition


async def test_the_old_notifications_index_is_gone(client):
    # user_id is the first column of the new one: nothing is lost
    assert "ix_notifications_user_id" not in await _indexes()


async def test_the_planner_uses_them_for_the_real_queries(client):
    """With a sequential scan forbidden, the queries of the repositories can
    only be answered through these indexes."""
    user = uuid.uuid4()
    queries = {
        "ix_gamesessions_status_deadline":
            "SELECT id FROM gamesessions WHERE status = 'VOTING' AND deadline IS NOT NULL "
            "AND deadline <= now() ORDER BY deadline",
        "ix_notifications_user_id_created_at":
            f"SELECT id FROM notifications WHERE user_id = '{user}' ORDER BY created_at DESC LIMIT 50",
        "ix_gamesessions_play_group_id":
            f"SELECT id FROM gamesessions WHERE play_group_id = '{user}'",
    }
    async with engine.connect() as conn:
        await conn.execute(text("SET enable_seqscan = off"))
        for index, query in queries.items():
            plan = "\n".join((await conn.execute(text("EXPLAIN " + query))).scalars())
            assert index in plan, f"{index} not used:\n{plan}"


async def test_the_notification_list_still_comes_newest_first(client, make_user, make_group, make_session):
    admin = await make_user()
    friend = await make_user()
    group = await make_group(admin, friend)
    for _ in range(3):
        await make_session(admin, group)

    response = await client.get("/api/notifications/", headers=friend.headers)

    dates = [n["created_at"] for n in response.json()]
    assert len(dates) >= 3 and dates == sorted(dates, reverse=True)


def _alembic(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
    )


@pytest.fixture
async def one_revision_back():
    await engine.dispose()
    result = _alembic("downgrade", PREVIOUS_REVISION)
    assert result.returncode == 0, result.stderr
    try:
        yield
    finally:
        await engine.dispose()
        result = _alembic("upgrade", "head")
        await engine.dispose()
        assert result.returncode == 0, result.stderr


async def test_downgrade_restores_the_old_index_and_upgrade_swaps_it_again(one_revision_back):
    found = await _indexes()
    assert "ix_notifications_user_id" in found
    assert not set(NEW) & set(found)

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    found = await _indexes()
    assert set(NEW) <= set(found) and "ix_notifications_user_id" not in found


async def test_an_interrupted_build_left_invalid_is_rebuilt(one_revision_back):
    async with engine.begin() as conn:
        await conn.execute(text("CREATE INDEX ix_gamesessions_status_deadline ON gamesessions (created_at)"))
        await conn.execute(text(
            "UPDATE pg_index SET indisvalid = false WHERE indexrelid = 'ix_gamesessions_status_deadline'::regclass"
        ))
    await engine.dispose()

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    _table, valid, definition = (await _indexes())["ix_gamesessions_status_deadline"]
    assert valid and "(status, deadline)" in definition
