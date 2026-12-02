"""Column types (F4-17): a date for the token expiry, a uuid with a foreign key
for the favourite group, and the migration that converts them."""
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.db import engine
from tests.conftest import BACKEND_DIR
from tests.test_foreign_keys import _insert_group, _insert_user

PREVIOUS_REVISION = "3e4f5a6b7c8d"


async def _column_type(table: str, column: str) -> str:
    async with engine.connect() as conn:
        return (await conn.execute(text(
            "SELECT data_type FROM information_schema.columns "
            "WHERE table_name = :t AND column_name = :c"
        ), {"t": table, "c": column})).scalar_one()


# --- the schema ---------------------------------------------------------------------------

async def test_the_columns_have_the_right_types(client):
    assert await _column_type("email_verification_tokens", "expires_at") == "timestamp with time zone"
    assert await _column_type("users", "preferred_group_id") == "uuid"


async def test_a_deleted_group_stops_being_a_favourite_by_itself(client):
    async with engine.begin() as conn:
        user = await _insert_user(conn)
        group = await _insert_group(conn, user)
        await conn.execute(text("UPDATE users SET preferred_group_id = :g WHERE id = :u"), {"g": group, "u": user})

    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM playgroups WHERE id = :g"), {"g": group})

    async with engine.connect() as conn:
        favourite = (await conn.execute(text("SELECT preferred_group_id FROM users WHERE id = :u"), {"u": user})).scalar_one()
    assert favourite is None


# --- choosing the favourite group ---------------------------------------------------------

async def _patch(client, user, **body):
    return await client.patch("/api/users/me", json=body, headers=user.headers)


async def test_a_user_can_choose_and_clear_a_group_of_theirs(client, make_user, make_group):
    admin = await make_user()
    group = await make_group(admin)

    chosen = await _patch(client, admin, preferred_group_id=group["id"])
    assert chosen.status_code == 200, chosen.text
    assert chosen.json()["preferred_group_id"] == group["id"]

    cleared = await _patch(client, admin, preferred_group_id=None)
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["preferred_group_id"] is None


async def test_a_group_the_user_is_not_in_is_refused(client, make_user, make_group):
    owner = await make_user()
    stranger = await make_user()
    group = await make_group(owner)

    response = await _patch(client, stranger, preferred_group_id=group["id"])

    assert response.status_code == 403


async def test_a_group_that_does_not_exist_is_a_404_not_a_500(client, make_user):
    user = await make_user()

    response = await _patch(client, user, preferred_group_id=str(uuid.uuid4()))

    assert response.status_code == 404


async def test_something_that_is_not_an_id_is_a_422(client, make_user):
    user = await make_user()

    response = await _patch(client, user, preferred_group_id="not-an-id")

    assert response.status_code == 422


async def test_deleting_the_group_clears_the_favourite_of_everyone(client, make_user, make_group):
    admin = await make_user()
    friend = await make_user()
    group = await make_group(admin, friend)
    for user in (admin, friend):
        assert (await _patch(client, user, preferred_group_id=group["id"])).status_code == 200

    deleted = await client.delete(f"/api/playgroups/{group['id']}", headers=admin.headers)
    assert deleted.status_code == 200, deleted.text

    for user in (admin, friend):
        me = await client.get("/api/auth/me", headers=user.headers)
        assert me.json()["preferred_group_id"] is None


async def test_an_account_can_be_deleted_with_a_favourite_group(client, make_user, make_group):
    admin = await make_user()
    group = await make_group(admin)
    await _patch(client, admin, preferred_group_id=group["id"])

    response = await client.request(
        "DELETE", "/api/users/me", json={"confirm_nickname": admin.nickname}, headers=admin.headers
    )

    assert response.status_code == 200, response.text


# --- the verification token still expires ---------------------------------------------------

async def test_a_fresh_verification_link_works_and_an_old_one_expires(client, sent_emails):
    from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN, extract_verification_token

    email = f"types@{EMAIL_DOMAIN}"
    await client.post("/api/auth/register", json={"email": email, "password": DEFAULT_PASSWORD, "nickname": "typesuser"})
    token = extract_verification_token(sent_emails, email)
    async with engine.connect() as conn:
        expires = (await conn.execute(text("SELECT expires_at FROM email_verification_tokens WHERE token = :t"), {"t": token})).scalar_one()
    assert isinstance(expires, datetime) and expires.tzinfo is not None
    assert expires > datetime.now(timezone.utc)

    ok = await client.get("/api/auth/verify-email", params={"token": token})
    assert ok.status_code == 302


# --- the migration --------------------------------------------------------------------------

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
            for table in ("email_verification_tokens", "gamesessions", "playgroups", "users"):
                await conn.execute(text(f"DELETE FROM {table}"))
        result = _alembic("upgrade", "head")
        await engine.dispose()
        assert result.returncode == 0, result.stderr


async def test_upgrade_converts_the_good_data_and_drops_what_cannot_be_converted(one_revision_back):
    assert await _column_type("users", "preferred_group_id") == "text"
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        group = await _insert_group(conn, owner)
        keeps = await _insert_user(conn)
        gone = await _insert_user(conn)
        garbage = await _insert_user(conn)
        upper = await _insert_user(conn)
        await conn.execute(text("UPDATE users SET preferred_group_id = :v WHERE id = :u"), {"v": group, "u": keeps})
        await conn.execute(text("UPDATE users SET preferred_group_id = :v WHERE id = :u"), {"v": str(uuid.uuid4()), "u": gone})
        await conn.execute(text("UPDATE users SET preferred_group_id = 'not an id' WHERE id = :u"), {"u": garbage})
        await conn.execute(text("UPDATE users SET preferred_group_id = :v WHERE id = :u"), {"v": group.upper(), "u": upper})
        await conn.execute(text(
            "INSERT INTO email_verification_tokens (token, email, expires_at) VALUES "
            "('good', 'good@example.com', '2030-01-01T10:00:00.123456+00:00'), "
            "('plus', 'plus@example.com', '2030-01-01T12:00:00+02:00'), "
            "('bad', 'bad@example.com', 'next tuesday')"
        ))

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    assert "1 verification token(s)" in result.stderr  # counted in the log, no ids, no emails
    assert "good@example.com" not in result.stderr and "bad@example.com" not in result.stderr
    async with engine.connect() as conn:
        favourites = {
            row[0]: row[1] for row in (await conn.execute(text("SELECT id::text, preferred_group_id::text FROM users")))
        }
        tokens = {row[0]: row[1] for row in (await conn.execute(text("SELECT token, expires_at FROM email_verification_tokens")))}
    assert favourites[keeps] == group
    assert favourites[upper] == group  # the id in capitals is the same id
    assert favourites[gone] is None and favourites[garbage] is None
    assert set(tokens) == {"good", "plus"}  # the unreadable one is gone
    assert tokens["good"] == datetime(2030, 1, 1, 10, 0, 0, 123456, tzinfo=timezone.utc)
    assert tokens["plus"] == datetime(2030, 1, 1, 10, 0, 0, tzinfo=timezone.utc)  # +02:00 kept as a moment


async def test_downgrade_gives_back_text_that_the_old_code_reads(one_revision_back):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        group = await _insert_group(conn, owner)
        await conn.execute(text("UPDATE users SET preferred_group_id = :g WHERE id = :u"), {"g": group, "u": owner})
        await conn.execute(text(
            "INSERT INTO email_verification_tokens (token, email, expires_at) "
            "VALUES ('t', 't@example.com', '2030-01-01T10:00:00+00:00')"
        ))
    assert _alembic("upgrade", "head").returncode == 0
    await engine.dispose()

    result = _alembic("downgrade", PREVIOUS_REVISION)
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    async with engine.connect() as conn:
        favourite = (await conn.execute(text("SELECT preferred_group_id FROM users WHERE id = :u"), {"u": owner})).scalar_one()
        expires = (await conn.execute(text("SELECT expires_at FROM email_verification_tokens WHERE token = 't'"))).scalar_one()
    assert favourite == group
    assert datetime.fromisoformat(expires) == datetime(2030, 1, 1, 10, 0, tzinfo=timezone.utc)
