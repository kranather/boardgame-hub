"""Auth and input hardening (F1-14)."""
import os
import subprocess
import sys
from datetime import datetime, timezone

import pytest

from tests.conftest import BACKEND_DIR, DEFAULT_PASSWORD, EMAIL_DOMAIN


# ---------------------------------------------------------------------------
# JWT_SECRET is mandatory outside development
# ---------------------------------------------------------------------------

def _run_python(code: str, **env) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND_DIR, env={**os.environ, **env}, capture_output=True, text=True,
    )


def _import_config(**env) -> subprocess.CompletedProcess:
    return _run_python("import app.config as c; print(len(c.JWT_SECRET))", **env)


@pytest.mark.parametrize("secret", ["", "..."])
def test_app_refuses_to_start_without_jwt_secret(secret):
    result = _run_python("import server", ENVIRONMENT="production", JWT_SECRET=secret)

    assert result.returncode != 0
    assert "JWT_SECRET is not set" in result.stderr


def test_development_falls_back_to_a_local_secret():
    result = _import_config(ENVIRONMENT="development", JWT_SECRET="")

    assert result.returncode == 0, result.stderr


def _migration_model_imports() -> str:
    """The `from app... import ...` lines of alembic/env.py, i.e. what
    `alembic upgrade head` imports before touching the database."""
    import ast

    tree = ast.parse((BACKEND_DIR / "alembic" / "env.py").read_text(encoding="utf-8"))
    lines = [
        ast.unparse(node)
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("app.")
    ]
    assert lines, "no app imports found in alembic/env.py"
    return "\n".join(lines)


def test_migrations_do_not_need_the_jwt_secret():
    """F1-21: the pipeline runs `alembic upgrade head` in a step that only has the DB
    credentials. Importing the ORM models pulled in app.config, which refused
    to load without JWT_SECRET, so every deploy failed before migrating."""
    result = _run_python(_migration_model_imports(), ENVIRONMENT="testing", JWT_SECRET="")

    assert result.returncode == 0, result.stderr


def test_configured_secret_is_used():
    result = _import_config(ENVIRONMENT="production", JWT_SECRET="x" * 64)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "64"


# ---------------------------------------------------------------------------
# Login does not reveal which accounts exist
# ---------------------------------------------------------------------------

async def _login(client, identifier: str, password: str):
    return await client.post("/api/auth/login", json={"identifier": identifier, "password": password})


async def test_unknown_user_and_wrong_password_look_the_same(client, make_user):
    user = await make_user()

    unknown = await _login(client, f"nobody@{EMAIL_DOMAIN}", DEFAULT_PASSWORD)
    unknown_nick = await _login(client, "nobodyatall", DEFAULT_PASSWORD)
    wrong = await _login(client, user.email, "wrong-password-123")

    assert unknown.status_code == unknown_nick.status_code == wrong.status_code == 401
    assert unknown.json() == unknown_nick.json() == wrong.json() == {"detail": "Invalid credentials"}


async def test_unverified_account_is_revealed_only_with_the_right_password(client):
    email = f"unverified@{EMAIL_DOMAIN}"
    await client.post(
        "/api/auth/register",
        json={"email": email, "password": DEFAULT_PASSWORD, "nickname": "unverified"},
    )

    wrong = await _login(client, email, "wrong-password-123")
    right = await _login(client, email, DEFAULT_PASSWORD)

    assert wrong.status_code == 401 and wrong.json() == {"detail": "Invalid credentials"}
    assert right.status_code == 403
    assert "not verified" in right.json()["detail"]


# ---------------------------------------------------------------------------
# Malformed ids are 422, not 500
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/boardgames/not-a-uuid"),
        ("get", "/api/boardgames/not-a-uuid/sources"),
        ("post", "/api/library/not-a-uuid"),
        ("delete", "/api/library/not-a-uuid"),
        ("get", "/api/gamesessions/not-a-uuid"),
        ("patch", "/api/gamesessions/not-a-uuid/cancel"),
        ("post", "/api/playgroups/not-a-uuid/invitations"),
    ],
)
async def test_malformed_path_ids_return_422(client, make_user, method, path):
    user = await make_user()

    response = await client.request(method, path, headers=user.headers)

    assert response.status_code == 422


async def test_malformed_ids_in_bodies_return_422(client, make_user, make_group):
    user = await make_user()
    group = await make_group(user)

    respond = await client.post(
        "/api/gamesessions/not-a-uuid/respond", json={"status": "accepted"}, headers=user.headers
    )
    invite = await client.post(
        "/api/playgroups/not-a-uuid/direct-invite", json={"identifier": "x"}, headers=user.headers
    )
    bad_option = await client.post(
        "/api/gamesessions/",
        json={
            "play_group_id": group["id"],
            "date_selection_type": "fixed",
            "fixed_date": datetime.now(timezone.utc).isoformat(),
            "game_selection_type": "poll",
            "game_options": [{"boardgame_id": "not-a-uuid"}],
        },
        headers=user.headers,
    )
    bad_invited = await client.post(
        "/api/gamesessions/",
        json={
            "play_group_id": group["id"],
            "date_selection_type": "fixed",
            "fixed_date": datetime.now(timezone.utc).isoformat(),
            "game_selection_type": "fixed",
            "invited_user_ids": ["not-a-uuid"],
        },
        headers=user.headers,
    )

    assert [r.status_code for r in (respond, invite, bad_option, bad_invited)] == [422] * 4


async def test_invited_user_ids_still_filter_participants(client, make_user, make_group, make_session):
    admin = await make_user()
    invited = await make_user()
    excluded = await make_user()
    group = await make_group(admin, invited, excluded)

    session = await make_session(admin, group, invited_user_ids=[invited.id])

    assert {p["user_id"] for p in session["participants"]} == {admin.id, invited.id}


async def test_check_duplicate_named_sources_is_not_captured(client, make_user):
    user = await make_user()

    response = await client.get("/api/boardgames/check-duplicate/sources", headers=user.headers)

    assert response.status_code == 200, response.text
    assert response.json()["is_duplicate"] is False


# ---------------------------------------------------------------------------
# Group / session edge cases
# ---------------------------------------------------------------------------

async def test_promote_non_member_returns_404(client, make_user, make_group):
    admin = await make_user()
    outsider = await make_user()
    group = await make_group(admin)

    response = await client.patch(
        f"/api/playgroups/{group['id']}/members/{outsider.id}/promote", headers=admin.headers
    )

    assert response.status_code == 404


async def test_cannot_respond_to_cancelled_session(client, make_user, make_group, make_session):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)
    session = await make_session(admin, group)
    await client.patch(f"/api/gamesessions/{session['id']}/cancel", headers=admin.headers)

    response = await client.post(
        f"/api/gamesessions/{session['id']}/respond", json={"status": "accepted"}, headers=member.headers
    )

    assert response.status_code == 409


async def test_cannot_respond_pending(client, make_user, make_group, make_session):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)
    session = await make_session(admin, group)

    response = await client.post(
        f"/api/gamesessions/{session['id']}/respond", json={"status": "pending"}, headers=member.headers
    )

    assert response.status_code == 400
