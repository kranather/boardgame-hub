"""Migration 20261122_case_insensitive_email (F1-09).

Runs the real migration on the test database: downgrade to the previous
revision, seed rows with mixed-case emails, upgrade, check the result. The
schema is always brought back to head afterwards.
"""
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from tests.conftest import BACKEND_DIR

PREVIOUS_REVISION = "f7a8b9c0d1e2"


def _alembic(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
    )


async def _reset_pool() -> None:
    # Schema changes invalidate asyncpg's cached statements on pooled connections.
    from app.db import engine

    await engine.dispose()


async def _insert_user(conn, email: str, nickname: str) -> str:
    user_id = str(uuid.uuid4())
    await conn.execute(
        text(
            "INSERT INTO users (id, email, nickname, password_hash, theme_preference, "
            "is_email_verified, created_at, oauth_accounts) "
            "VALUES (:id, :email, :nickname, 'x', 'dark', true, :now, '[]'::jsonb)"
        ),
        {"id": user_id, "email": email, "nickname": nickname, "now": datetime.now(timezone.utc)},
    )
    return user_id


@pytest.fixture
async def at_previous_revision():
    from app.db import engine

    await _reset_pool()
    result = _alembic("downgrade", PREVIOUS_REVISION)
    assert result.returncode == 0, result.stderr
    try:
        yield engine
    finally:
        await _reset_pool()
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM email_verification_tokens"))
            await conn.execute(text("DELETE FROM users"))
        result = _alembic("upgrade", "head")
        await _reset_pool()
        assert result.returncode == 0, result.stderr


async def test_upgrade_lowercases_emails_and_adds_index(at_previous_revision):
    engine = at_previous_revision
    async with engine.begin() as conn:
        user_id = await _insert_user(conn, "Mario.Rossi@Example.COM", "mario")
        await conn.execute(
            text("INSERT INTO email_verification_tokens (token, email, expires_at) "
                 "VALUES ('t-old', 'Luigi@Example.com', '2026-01-01T00:00:00+00:00'), "
                 "       ('t-new', 'luigi@example.com', '2026-12-01T00:00:00+00:00')")
        )

    result = _alembic("upgrade", "head")
    await _reset_pool()
    assert result.returncode == 0, result.stderr

    async with engine.connect() as conn:
        email = (await conn.execute(
            text("SELECT email FROM users WHERE id = :id"), {"id": user_id}
        )).scalar_one()
        tokens = (await conn.execute(
            text("SELECT token, email FROM email_verification_tokens ORDER BY token")
        )).all()
        index = (await conn.execute(
            text("SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_users_email_lower'")
        )).scalar_one()

    assert email == "mario.rossi@example.com"
    assert [tuple(t) for t in tokens] == [("t-new", "luigi@example.com")]
    assert "lower(email)" in index


async def test_upgrade_refuses_case_variant_duplicates(at_previous_revision):
    engine = at_previous_revision
    async with engine.begin() as conn:
        first = await _insert_user(conn, "anna@example.com", "anna1")
        second = await _insert_user(conn, "Anna@Example.com", "anna2")

    result = _alembic("upgrade", "head")
    await _reset_pool()

    assert result.returncode != 0
    assert "shared by several users" in result.stderr
    assert first in result.stderr and second in result.stderr
    assert "anna@example.com" not in result.stderr.lower()  # no emails in CI logs
    async with engine.connect() as conn:
        emails = sorted((await conn.execute(text("SELECT email FROM users"))).scalars())
    assert emails == ["Anna@Example.com", "anna@example.com"]  # untouched
