"""The app role can use the tables of the groups, and every table made later
by a migration (0f1a2b3c4d5e, after the testing pipeline stopped at
db-privileges for F6-01a)."""
import os
import subprocess
import sys

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.db import engine
from tests.conftest import BACKEND_DIR, DATABASE_URL

PREVIOUS_REVISION = "9e0f1a2b3c4d"
APP_ROLE = "bgh_app_grants_test"


def _alembic(*args: str, app_role: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["DATABASE_URL_APP"] = make_url(DATABASE_URL).set(username=app_role).render_as_string(hide_password=False)
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR, env=env, capture_output=True, text=True,
    )


async def _can(table: str, privilege: str) -> bool:
    async with engine.connect() as conn:
        return (await conn.execute(
            text("SELECT has_table_privilege(:r, :t, :p)"), {"r": APP_ROLE, "t": table, "p": privilege}
        )).scalar()


@pytest.fixture
async def app_role_and_one_revision_back():
    async with engine.begin() as conn:
        await conn.execute(text(f"DROP ROLE IF EXISTS {APP_ROLE}"))
        await conn.execute(text(f"CREATE ROLE {APP_ROLE} NOLOGIN"))
    await engine.dispose()
    result = _alembic("downgrade", PREVIOUS_REVISION, app_role=APP_ROLE)
    assert result.returncode == 0, result.stderr
    try:
        yield
    finally:
        await engine.dispose()
        async with engine.begin() as conn:
            await conn.execute(text("DROP TABLE IF EXISTS made_later"))
            # its grants and the default privileges for it, then the role
            await conn.execute(text(f"DROP OWNED BY {APP_ROLE}"))
            await conn.execute(text(f"DROP ROLE {APP_ROLE}"))
        await engine.dispose()
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr


async def test_upgrade_grants_the_group_tables_and_the_tables_made_later(app_role_and_one_revision_back):
    assert not await _can("playgroup_members", "SELECT")

    result = _alembic("upgrade", "head", app_role=APP_ROLE)
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    for table in ("playgroup_members", "playgroup_invitations"):
        for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
            assert await _can(table, privilege), (table, privilege)
    # a table made afterwards by the same role (as the next migration would)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE TABLE made_later (id int)"))
    assert await _can("made_later", "SELECT") and await _can("made_later", "DELETE")
