"""GIN indexes on the JSONB columns searched with @> (F4-15), and the migration."""
import os
import subprocess
import sys

import pytest
from sqlalchemy import text

from app.db import engine
from tests.conftest import BACKEND_DIR

PREVIOUS_REVISION = "1c2d3e4f5a6b"

INDEXES = {
    "ix_playgroups_members_gin": "playgroups",
    "ix_playgroups_invitations_gin": "playgroups",
    "ix_gamesessions_participants_gin": "gamesessions",
}


async def _index_info():
    async with engine.connect() as conn:
        rows = (await conn.execute(text(
            "SELECT c.relname, t.relname, i.indisvalid, pg_get_indexdef(i.indexrelid) "
            "FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
            "JOIN pg_class t ON t.oid = i.indrelid WHERE c.relname LIKE 'ix\\_%\\_gin'"
        ))).all()
    return {name: (table, valid, definition) for name, table, valid, definition in rows}


async def test_the_indexes_exist_valid_and_of_the_right_kind(client):
    found = await _index_info()

    assert set(found) == set(INDEXES)
    for name, table in INDEXES.items():
        found_table, valid, definition = found[name]
        assert found_table == table and valid, name
        assert "USING gin" in definition and "jsonb_path_ops" in definition, definition


async def test_the_planner_can_use_them_for_the_real_queries(client):
    """With a sequential scan forbidden, the containment searches of the
    repositories go through the index (they could not otherwise)."""
    queries = {
        "ix_playgroups_members_gin":
            "SELECT id FROM playgroups WHERE members @> '[{\"user_id\": \"x\"}]'::jsonb",
        "ix_playgroups_invitations_gin":
            "SELECT id FROM playgroups WHERE invitations @> '[{\"code\": \"x\", \"used\": false}]'::jsonb",
        "ix_gamesessions_participants_gin":
            "SELECT id FROM gamesessions WHERE participants @> '[{\"user_id\": \"x\"}]'::jsonb",
    }
    async with engine.connect() as conn:
        await conn.execute(text("SET enable_seqscan = off"))
        for index, query in queries.items():
            plan = "\n".join(
                (await conn.execute(text("EXPLAIN " + query))).scalars()
            )
            assert index in plan, f"{index} not used:\n{plan}"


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


async def test_downgrade_drops_the_indexes_and_upgrade_builds_them(one_revision_back):
    assert await _index_info() == {}

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    assert set(await _index_info()) == set(INDEXES)


async def test_an_interrupted_build_left_invalid_is_rebuilt(one_revision_back):
    # what an interrupted CREATE INDEX CONCURRENTLY leaves: the index, marked invalid
    async with engine.begin() as conn:
        await conn.execute(text("CREATE INDEX ix_playgroups_members_gin ON playgroups (name)"))
        await conn.execute(text(
            "UPDATE pg_index SET indisvalid = false WHERE indexrelid = 'ix_playgroups_members_gin'::regclass"
        ))
    await engine.dispose()

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    found = await _index_info()
    _table, valid, definition = found["ix_playgroups_members_gin"]
    assert valid and "USING gin" in definition  # not the leftover btree on name
