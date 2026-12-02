"""One transaction per request (F4-01).

Before: every repository method opened and committed its own session, so a
multi-step flow that failed halfway left the first steps in the DB (a user
without a library, a group without its sessions, a vote counted on a session
that never closed). Now the repositories of a request share one session that
is committed at the end, or rolled back as a whole on any exception.

Each test makes a later step fail and checks that the earlier ones are gone.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app.repositories.postgresqldb.postgres_email_verification_repository import (
    PostgresEmailVerificationRepository,
)
from app.repositories.postgresqldb.postgres_gamesessions_repository import (
    PostgresGameSessionsRepository,
)
from app.repositories.postgresqldb.postgres_notifications_repository import (
    PostgresNotificationsRepository,
)
from app.repositories.postgresqldb.postgres_playgroups_repository import (
    PostgresPlaygroupRepository,
)
from app.repositories.postgresqldb.postgres_user_libraries_repository import (
    PostgresUserLibrariesRepository,
)
from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository
from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN, extract_verification_token


class Boom(RuntimeError):
    pass


async def _boom(*args, **kwargs):
    raise Boom("simulated failure")


def _day(offset: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat()


async def test_register_is_rolled_back_when_a_later_step_fails(client, monkeypatch):
    """users.create succeeds, user_libraries.create fails: no user is left."""
    monkeypatch.setattr(PostgresUserLibrariesRepository, "create", _boom)
    email = f"uow-register@{EMAIL_DOMAIN}"

    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": DEFAULT_PASSWORD, "nickname": "uowregister"},
    )
    assert response.status_code == 500  # logged and answered by the middleware (F7-02)

    assert await PostgresUserRepository().get_by_email(email) is None


async def test_group_deletion_keeps_the_sessions_when_it_fails(
    client, monkeypatch, make_user, make_group, make_session
):
    """Sessions are deleted first, then the group: if the second step fails
    the sessions must still be there."""
    admin = await make_user()
    group = await make_group(admin)
    session = await make_session(admin, group)
    monkeypatch.setattr(PostgresPlaygroupRepository, "delete", _boom)

    response = await client.delete(f"/api/playgroups/{group['id']}", headers=admin.headers)
    assert response.status_code == 500

    assert await PostgresGameSessionsRepository().get_by_id(session["id"]) is not None
    assert await PostgresPlaygroupRepository().get_by_id(group["id"]) is not None


async def test_last_vote_is_rolled_back_when_closing_fails(
    client, monkeypatch, make_user, make_group, make_session, make_boardgame
):
    """The last vote closes the session and notifies the participants: if the
    notification fails, neither the vote nor the closing is stored."""
    admin = await make_user()
    alice = await make_user()
    group = await make_group(admin, alice)
    game_a = await make_boardgame(admin)
    game_b = await make_boardgame(admin)
    session = await make_session(
        admin, group,
        game_selection_type="poll",
        game_options=[{"boardgame_id": game_a["id"]}, {"boardgame_id": game_b["id"]}],
    )
    session_id = session["id"]
    option_id = session["game_poll"]["options"][0]["id"]

    response = await client.post(
        f"/api/gamesessions/{session_id}/respond", json={"status": "accepted"}, headers=alice.headers
    )
    assert response.status_code == 200, response.text
    response = await client.post(
        f"/api/gamesessions/{session_id}/vote/game",
        json={"option_ids": [option_id]}, headers=admin.headers,
    )
    assert response.status_code == 200, response.text

    monkeypatch.setattr(PostgresNotificationsRepository, "create_new_notification", _boom)
    response = await client.post(
        f"/api/gamesessions/{session_id}/vote/game",
        json={"option_ids": [option_id]}, headers=alice.headers,
    )
    assert response.status_code == 500

    stored = await PostgresGameSessionsRepository().get_by_id(session_id)
    assert stored is not None
    assert stored.status.value == "voting"
    assert stored.game_poll is not None
    assert all(str(v.user_id) != alice.id for v in stored.game_poll.votes)


async def test_request_writes_are_shared_within_the_request(
    client, make_user, make_group, make_session
):
    """Non-regression: a successful multi-step flow still commits everything
    (sessions and group both gone)."""
    admin = await make_user()
    group = await make_group(admin)
    session = await make_session(admin, group)

    response = await client.delete(f"/api/playgroups/{group['id']}", headers=admin.headers)
    assert response.status_code == 200, response.text

    assert await PostgresGameSessionsRepository().get_by_id(session["id"]) is None
    assert await PostgresPlaygroupRepository().get_by_id(group["id"]) is None


async def test_expired_verification_token_is_still_deleted(client, sent_emails):
    """verify-email answers 410 for an expired link and deletes the token. The
    410 must not roll the deletion back."""
    from app.db import get_db_session
    from app.orm_models.email_verification_token import EmailVerificationTokenTable

    email = f"uow-expired@{EMAIL_DOMAIN}"
    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": DEFAULT_PASSWORD, "nickname": "uowexpired"},
    )
    assert response.status_code == 200, response.text
    token = extract_verification_token(sent_emails, email)

    async with get_db_session() as db:
        await db.execute(
            update(EmailVerificationTokenTable)
            .where(EmailVerificationTokenTable.token == token)
            .values(expires_at=datetime.fromisoformat(_day(-1)))
        )

    response = await client.get("/api/auth/verify-email", params={"token": token})
    assert response.status_code == 410, response.text
    assert "expired" in response.json()["detail"]

    assert await PostgresEmailVerificationRepository().get_by_token(token) is None


async def test_locked_update_rereads_a_row_already_loaded_in_the_request(
    client, make_user, make_group, make_session, make_boardgame
):
    """In a request the session keeps the rows it has read. A method that
    locks a row (SELECT ... FOR UPDATE) must work on its current content,
    not on the copy read earlier, or it overwrites what another request
    committed in between (lost update)."""
    import uuid as _uuid

    from app.db import get_db_session

    admin = await make_user()
    alice = await make_user()
    group = await make_group(admin, alice)
    game_a = await make_boardgame(admin)
    game_b = await make_boardgame(admin)
    session = await make_session(
        admin, group,
        game_selection_type="poll",
        game_options=[{"boardgame_id": game_a["id"]}, {"boardgame_id": game_b["id"]}],
    )
    session_id = _uuid.UUID(session["id"])
    option_id = _uuid.UUID(session["game_poll"]["options"][0]["id"])

    async with get_db_session() as db:
        from app.orm_models.game_session import GameSessionTable

        request_repo = PostgresGameSessionsRepository(db)
        # The identity map holds rows weakly: keep a reference, as code still
        # using the row would, so the stale copy stays in the session.
        cached_row = await db.get(GameSessionTable, session_id)
        assert cached_row is not None

        # Another request votes and commits meanwhile.
        await PostgresGameSessionsRepository().replace_session_game_votes(
            session_id, _uuid.UUID(admin.id), [(option_id, [])]
        )

        await request_repo.replace_session_game_votes(
            session_id, _uuid.UUID(alice.id), [(option_id, [])]
        )

    stored = await PostgresGameSessionsRepository().get_by_id(session_id)
    assert stored is not None and stored.game_poll is not None
    voters = {str(v.user_id) for v in stored.game_poll.votes}
    assert voters == {admin.id, alice.id}
