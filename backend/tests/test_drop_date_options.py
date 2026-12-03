"""The legacy column gamesessions.date_options is dropped (F4-18)."""
import os
import subprocess
import sys

import pytest
from sqlalchemy import text

from app.db import engine
from tests.conftest import BACKEND_DIR
from tests.test_foreign_keys import _insert_group, _insert_session, _insert_user

PREVIOUS_REVISION = "4f5a6b7c8d9e"
OPTIONS = '[{"id": "11111111-1111-1111-1111-111111111111", "date": "2030-01-01T00:00:00+00:00", "time": null}]'
POLL = '{"poll_type": "date", "options": ' + OPTIONS + ', "votes": []}'


async def _has_column() -> bool:
    async with engine.connect() as conn:
        return bool((await conn.execute(text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'gamesessions' AND column_name = 'date_options'"
        ))).first())


async def test_the_column_is_gone_and_a_date_poll_session_still_works(client, make_user, make_group, make_session):
    assert not await _has_column()
    admin = await make_user()
    group = await make_group(admin)

    # the request still takes date_options: they become the date poll
    session = await make_session(
        admin, group, date_selection_type="poll", fixed_date=None,
        date_options=[{"date": "2030-01-01T00:00:00+00:00"}, {"date": "2030-01-02T00:00:00+00:00"}],
    )

    assert len(session["date_poll"]["options"]) == 2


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
        async with engine.begin() as conn:
            for table in ("gamesessions", "playgroups", "users"):
                await conn.execute(text(f"DELETE FROM {table}"))
        result = _alembic("upgrade", "head")
        await engine.dispose()
        assert result.returncode == 0, result.stderr


async def _session_with(date_options: str | None, date_poll: str | None) -> None:
    async with engine.begin() as conn:
        user = await _insert_user(conn)
        group = await _insert_group(conn, user)
        session = await _insert_session(conn, group, user)
        await conn.execute(
            text("UPDATE gamesessions SET date_options = CAST(:o AS jsonb), date_poll = CAST(:p AS jsonb) WHERE id = :id"),
            {"o": date_options, "p": date_poll, "id": session},
        )


async def test_upgrade_drops_a_column_that_only_copies_the_poll(one_revision_back):
    assert await _has_column()
    await _session_with(OPTIONS, POLL)  # a copy of the poll
    await _session_with(None, None)  # fixed date, nothing in either
    await _session_with("[]", None)  # empty list

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    assert not await _has_column()


async def test_upgrade_refuses_options_that_exist_only_there(one_revision_back):
    await _session_with(OPTIONS, None)

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode != 0
    assert "1 session(s) have date options only" in result.stderr
    assert "Nothing was changed" in result.stderr
    assert await _has_column()
