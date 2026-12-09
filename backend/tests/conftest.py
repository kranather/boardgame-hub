"""Shared fixtures for the backend test-suite.

Database selection (first match wins):

1. ``TEST_DATABASE_URL`` -- an existing PostgreSQL 13+ database whose name
   ends in ``_test`` (safety guard: tables are truncated before every test).
   The database itself is never dropped.
2. Embedded PostgreSQL via ``pgserver`` (dev dependency) -- started
   automatically in the system temp directory; the test database is dropped
   and recreated on every run.

The schema is always built with ``alembic upgrade head``, so migrations are
exercised by every test run.

IMPORTANT: the environment is configured at import time, *before* any
``app.*`` module is imported, because ``app.config`` and ``app.db`` read
``os.environ`` when they are first imported. Test modules must import app
code inside tests/fixtures or after this conftest has been loaded (pytest
guarantees the latter).
"""
from __future__ import annotations

import itertools
import os
import re
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DB_NAME = "boardgame_hub_test"
DEFAULT_PASSWORD = "correct-horse-battery-staple"
EMAIL_DOMAIN = "mail.bgh-tests.com"

# Keeps the embedded server alive for the whole session (pgserver stops it
# when the object is garbage-collected / at interpreter exit).
_EMBEDDED_PG: Any = None


# ---------------------------------------------------------------------------
# Database + environment bootstrap (runs at import time)
# ---------------------------------------------------------------------------

def _resolve_database_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        url = make_url(explicit)
        if not (url.database or "").endswith("_test"):
            raise RuntimeError(
                "TEST_DATABASE_URL must point to a database whose name ends in "
                f"'_test' (got {url.database!r}): every test truncates all tables."
            )
        return url.set(drivername="postgresql+asyncpg").render_as_string(hide_password=False)

    try:
        import pgserver
    except ImportError as exc:  # pragma: no cover - environment problem
        raise RuntimeError(
            "No test database available: set TEST_DATABASE_URL or install the "
            "dev dependencies (pip install -r requirements-dev.txt) to get the "
            "embedded PostgreSQL server (pgserver)."
        ) from exc

    global _EMBEDDED_PG
    data_dir = Path(tempfile.gettempdir()) / "boardgame_hub_pytest_pg"
    _EMBEDDED_PG = pgserver.get_server(data_dir, cleanup_mode="stop")
    _EMBEDDED_PG.psql(f"DROP DATABASE IF EXISTS {TEST_DB_NAME} WITH (FORCE);")
    _EMBEDDED_PG.psql(f"CREATE DATABASE {TEST_DB_NAME};")
    url = make_url(_EMBEDDED_PG.get_uri()).set(
        drivername="postgresql+asyncpg", database=TEST_DB_NAME
    )
    return url.render_as_string(hide_password=False)


DATABASE_URL = _resolve_database_url()

# Explicit values (not setdefault): load_dotenv() in the app never overrides
# variables that already exist, so this also neutralises a developer's local
# backend/.env (no real emails, BGG calls or Google calls from tests).
os.environ.update(
    {
        "DATABASE_URL_APP": DATABASE_URL,
        "DATABASE_URL_MIGRATIONS": DATABASE_URL,
        "ENVIRONMENT": "testing",
        "REGISTRATION_ENABLED": "true",
        "JWT_SECRET": "test-jwt-secret-not-for-production",
        "APP_URL": "http://app.test",
        "API_URL": "http://api.test",
        "CORS_ORIGINS": "http://app.test",
        "COOKIE_DOMAIN": "",
        "SENDER_EMAIL_FROM": f"noreply@{EMAIL_DOMAIN}",
        "EMAIL_API_TOKEN": "",
        "BGG_API_TOKEN": "",
        "GOOGLE_CLIENT_ID": "",
        "GOOGLE_CLIENT_SECRET": "",
        "TOKEN_ENCRYPTION_KEY": "",
        "DEADLINE_SCHEDULER_DISABLED": "1",
        # never send test logs to a real Seq (env.example has its URL)
        "SEQ_URL": "",
        "SEQ_API_KEY": "",
        "LOG_LEVEL": "INFO",
        "SEQ_MIN_LEVEL": "INFO",
        "APP_VERSION": "test",
    }
)


# ---------------------------------------------------------------------------
# Cheap bcrypt (F2-07)
# ---------------------------------------------------------------------------
# Production hashes use bcrypt's default cost (12 rounds, ~0.3 s per hash and
# per check). Every `make_user` hashes once and verifies once, which made the
# suite take minutes. The minimum cost (4 rounds, ~1 ms) keeps the very same
# code path — real bcrypt hashes, real verification — and is applied before
# any app module is imported, so the login dummy hash (auth_router, F1-14) is
# cheap too. Application code is unchanged.
import bcrypt  # noqa: E402

_real_gensalt = bcrypt.gensalt
TEST_BCRYPT_ROUNDS = 4


def _test_gensalt(rounds: int = TEST_BCRYPT_ROUNDS, prefix: bytes = b"2b") -> bytes:
    return _real_gensalt(rounds=TEST_BCRYPT_ROUNDS, prefix=prefix)


bcrypt.gensalt = _test_gensalt


# ---------------------------------------------------------------------------
# Session-level fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session", autouse=True)
def _migrated_database() -> None:
    """Bring the test database schema to the latest Alembic revision."""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        pytest.exit(
            f"alembic upgrade head failed:\n{result.stdout}\n{result.stderr}",
            returncode=1,
        )


@pytest.fixture(scope="session", autouse=True)
async def _dispose_engine():
    yield
    from app.db import engine

    await engine.dispose()


# ---------------------------------------------------------------------------
# Per-test isolation
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
async def _clean_database(_migrated_database) -> None:
    """Empty every application table that has rows before each test.

    A TRUNCATE of every table costs about 0.2 s (it makes new files for each of
    them) and a test touches a handful of the ~25 tables: one query finds the
    ones with rows and only those are truncated."""
    from sqlalchemy import text

    from app.db import engine

    async with engine.begin() as conn:
        rows = await conn.execute(
            text(
                "SELECT tablename FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
            )
        )
        tables = [row[0] for row in rows]
        if not tables:
            return
        probes = " UNION ALL ".join(
            f"SELECT '{t}' WHERE EXISTS (SELECT 1 FROM \"{t}\")" for t in tables
        )
        used = [row[0] for row in await conn.execute(text(probes))]
        if used:
            quoted = ", ".join(f'"{t}"' for t in used)
            await conn.execute(text(f"TRUNCATE {quoted} RESTART IDENTITY CASCADE"))


@dataclass
class SentEmail:
    to: str
    subject: str
    html: str


@pytest.fixture(autouse=True)
def sent_emails(monkeypatch) -> list[SentEmail]:
    """Capture every outgoing email instead of calling Resend.

    Patches the low-level ``EmailService._send`` so it covers both the
    dependency-injected service and the places that instantiate
    ``EmailService()`` directly.
    """
    from app.services.email_services import EmailService

    outbox: list[SentEmail] = []

    def _fake_send(self, *, to: str, subject: str, html: str) -> None:
        outbox.append(SentEmail(to=to, subject=subject, html=html))

    monkeypatch.setattr(EmailService, "_send", _fake_send)
    return outbox


@pytest.fixture(autouse=True)
def _reset_verification_cooldown():
    """The resend-verification cooldown is in-process state: reset it per test."""
    from app.api import auth_router

    auth_router._last_verification_sent.clear()
    yield
    auth_router._last_verification_sent.clear()


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    """The rate limits (F4-11) are in-process state: reset them per test."""
    from app.helpers import rate_limit

    rate_limit.reset_all()
    yield
    rate_limit.reset_all()


# ---------------------------------------------------------------------------
# HTTP client
# ---------------------------------------------------------------------------

@pytest.fixture
async def client():
    """httpx client bound to the ASGI app (no network, no lifespan/scheduler)."""
    from httpx import ASGITransport, AsyncClient

    from server import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://api.test"
    ) as http_client:
        yield http_client


# ---------------------------------------------------------------------------
# Domain factories
# ---------------------------------------------------------------------------

_VERIFY_TOKEN_RE = re.compile(r"verify-email\?token=([A-Za-z0-9_\-]+)")


def extract_verification_token(outbox: list[SentEmail], email: str) -> str:
    """Return the verification token from the last welcome email sent to `email`."""
    for message in reversed(outbox):
        if message.to.lower() == email.lower():
            match = _VERIFY_TOKEN_RE.search(message.html)
            if match:
                return match.group(1)
    raise AssertionError(f"No verification email found for {email}")


@dataclass
class ApiUser:
    id: str
    email: str
    nickname: str
    password: str
    token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


@pytest.fixture
def make_user(client, sent_emails):
    """Factory: register, verify and log in a user. Returns an ApiUser."""
    counter = itertools.count(1)

    async def _make(
        nickname: str | None = None,
        email: str | None = None,
        password: str = DEFAULT_PASSWORD,
    ) -> ApiUser:
        nickname = nickname or f"player{next(counter)}{uuid.uuid4().hex[:6]}"
        # Stored and returned lowercased by the app (F1-09).
        email = (email or f"{nickname}@{EMAIL_DOMAIN}").lower()

        # Test setup, not the behaviour under test: a test may need many users
        # from the one address, more than the registration limit allows.
        from app.helpers import rate_limit

        rate_limit.REGISTER_IP.clear()
        response = await client.post(
            "/api/auth/register",
            json={"email": email, "password": password, "nickname": nickname},
        )
        assert response.status_code == 200, response.text

        token = extract_verification_token(sent_emails, email)
        response = await client.get("/api/auth/verify-email", params={"token": token})
        assert response.status_code == 302, response.text

        response = await client.post(
            "/api/auth/login", json={"identifier": email, "password": password}
        )
        assert response.status_code == 200, response.text
        body = response.json()
        return ApiUser(
            id=body["user"]["id"],
            email=email,
            nickname=nickname,
            password=password,
            token=body["access_token"],
        )

    return _make


@pytest.fixture
def make_group(client):
    """Factory: admin creates a group; each member joins via an invite code.

    Returns the group JSON as seen by the admin after all joins.
    """

    async def _make(admin: ApiUser, *members: ApiUser, name: str | None = None) -> dict:
        response = await client.post(
            "/api/playgroups/",
            json={"name": name or f"Group {uuid.uuid4().hex[:6]}"},
            headers=admin.headers,
        )
        assert response.status_code == 200, response.text
        group_id = response.json()["id"]

        for member in members:
            response = await client.post(
                f"/api/playgroups/{group_id}/invitations", headers=admin.headers
            )
            assert response.status_code == 200, response.text
            code = response.json()["code"]
            response = await client.post(
                f"/api/playgroups/join/{code}", headers=member.headers
            )
            assert response.status_code == 200, response.text

        response = await client.get(f"/api/playgroups/{group_id}", headers=admin.headers)
        assert response.status_code == 200, response.text
        return response.json()

    return _make


async def insert_manual_boardgame(name: str, **fields: Any) -> uuid.UUID:
    """Insert a game without bgg_id and with a "manual" source, as the old
    POST /boardgames did (removed with Q7): such rows can still be in the
    database, and the BGG import links them by name."""
    from app.helpers.helper_service import now_iso
    from app.repositories.models.boardgame_repo import (
        MetadataSourceDb, MetadataSourceType, NewBoardGameDb,
    )
    from app.repositories.postgresqldb.postgres_boardgames_repository import (
        PostgresBoardGameRepository,
    )

    data = {"canonical_name": name, **fields}
    return await PostgresBoardGameRepository().create(NewBoardGameDb(
        id=uuid.uuid4(),
        **data,
        metadata_sources=[MetadataSourceDb(
            source=MetadataSourceType.MANUAL, data=data, last_updated=now_iso(),
        )],
        bgg_id=None,
        created_at=now_iso(),
    ))


@pytest.fixture
def make_boardgame(client):
    """Factory: create a game without bgg_id in the owner's library."""

    async def _make(owner: ApiUser, name: str | None = None, **fields: Any) -> dict:
        from app.repositories.postgresqldb.postgres_user_libraries_repository import (
            PostgresUserLibrariesRepository,
        )

        game_id = await insert_manual_boardgame(
            name or f"Game {uuid.uuid4().hex[:8]}",
            **{"min_players": 2, "max_players": 4, **fields},
        )
        await PostgresUserLibrariesRepository().add_boardgame(uuid.UUID(owner.id), game_id)
        response = await client.get(f"/api/boardgames/{game_id}", headers=owner.headers)
        assert response.status_code == 200, response.text
        return response.json()

    return _make


@pytest.fixture
def make_session(client, make_boardgame):
    """Factory: create a game session.

    Defaults to a fixed date (tomorrow, UTC) and a fixed game owned by the
    creator; any request field can be overridden via keyword arguments
    (e.g. ``date_selection_type="poll", date_options=[...]``).
    """

    async def _make(creator: ApiUser, group: dict, **overrides: Any) -> dict:
        payload: dict[str, Any] = {
            "play_group_id": group["id"],
            "date_selection_type": "fixed",
            "fixed_date": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "game_selection_type": "fixed",
        }
        if "fixed_boardgame_id" not in overrides and overrides.get("game_selection_type", "fixed") == "fixed":
            game = await make_boardgame(creator)
            payload["fixed_boardgame_id"] = game["id"]
        payload.update(overrides)

        response = await client.post("/api/gamesessions/", json=payload, headers=creator.headers)
        assert response.status_code == 200, response.text
        return response.json()

    return _make
