"""Structured log events at the critical points (F7-03, docs/LOGGING.md).

Each test checks the message template and the properties Seq receives,
and that no email address ends up in the record.
"""
import logging
import uuid

import httpx
import pytest

from app.repositories.postgresqldb.postgres_import_job_repository import PostgresImportJobRepository
from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN
from tests.test_gamesession_state_machine import (  # noqa: F401  (fixtures)
    _day,
    _expire_deadline,
    _respond,
    _vote_date,
    _vote_game,
    poll_session,
)


@pytest.fixture
def logs(caplog):
    caplog.set_level(logging.INFO)

    def _find(prefix: str, logger: str | None = None):
        return [
            r for r in caplog.records
            if isinstance(r.msg, str) and r.msg.startswith(prefix)
            and (logger is None or r.name == logger)
        ]

    return _find


def _only(records):
    assert len(records) == 1, [r.getMessage() for r in records]
    return records[0]


def _no_email(record):
    """What is written: message, properties and traceback (redacted when the
    record was created). exc_info is the live exception, never written as is."""
    text = record.getMessage() + " " + " ".join(
        str(v) for k, v in vars(record).items() if k != "exc_info"
    )
    assert f"@{EMAIL_DOMAIN}" not in text


# --- game sessions ----------------------------------------------------------------


async def test_session_closed_when_everyone_voted(client, poll_session, logs):  # noqa: F811
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    await _respond(client, s["bob"], s["id"], "declined")
    for user in (s["admin"], s["alice"]):
        await _vote_date(client, user, s["id"], [s["dates"][0]])
        await _vote_game(client, user, s["id"], [s["games"][0]])

    record = _only(logs("Game session %(SessionId)s closed"))
    assert record.args == {"SessionId": s["id"], "Trigger": "all voted"}
    assert record.BoardgameId == s["game_ids"][0]
    assert record.getMessage() == f"Game session {s['id']} closed (all voted)"


async def test_session_moved_to_tie_break(client, poll_session, logs):  # noqa: F811
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    await _respond(client, s["bob"], s["id"], "declined")
    await _vote_date(client, s["admin"], s["id"], [s["dates"][0]])
    await _vote_date(client, s["alice"], s["id"], [s["dates"][1]])
    await _vote_game(client, s["admin"], s["id"], [s["games"][0]])
    await _vote_game(client, s["alice"], s["id"], [s["games"][0]])

    record = _only(logs("Game session %(SessionId)s moved to tie-break"))
    assert record.args == {"SessionId": s["id"]}
    assert (record.DateTie, record.GameTie, record.DeadlineExpired) == (True, False, False)


async def test_session_force_closed_by_admin(client, poll_session, logs):  # noqa: F811
    s = await poll_session()

    response = await client.post(
        f"/api/gamesessions/{s['id']}/force-close",
        json={"date_option_id": s["dates"][0], "boardgame_option_id": s["games"][1]},
        headers=s["admin"].headers,
    )

    assert response.status_code == 200, response.text
    record = _only(logs("Game session %(SessionId)s closed"))
    assert record.args["Trigger"] == "forced by admin"
    assert record.UserId == s["admin"].id
    assert record.BoardgameId == s["game_ids"][1]


async def test_session_cancelled_by_creator(client, poll_session, logs):  # noqa: F811
    s = await poll_session()

    response = await client.patch(f"/api/gamesessions/{s['id']}/cancel", headers=s["admin"].headers)

    assert response.status_code == 200, response.text
    record = _only(logs("Game session %(SessionId)s cancelled by"))
    # the creator of poll_session is also the group admin
    assert record.args == {"SessionId": s["id"], "By": "group admin"}


async def test_scheduler_tick_logs_its_outcome(client, poll_session, logs):  # noqa: F811
    from app.services.deadline_scheduler import reconcile_expired_sessions

    closing = await poll_session(deadline=_day(1))
    await _vote_date(client, closing["admin"], closing["id"], [closing["dates"][0]])
    await _vote_game(client, closing["admin"], closing["id"], [closing["games"][0]])
    await _expire_deadline(closing["id"])
    cancelling = await poll_session(deadline=_day(1))
    await _respond(client, cancelling["admin"], cancelling["id"], "declined")
    await _expire_deadline(cancelling["id"])

    await reconcile_expired_sessions()

    assert _only(logs("deadline scheduler: reconciling")).args == {"Expired": 2}
    summary = _only(logs("deadline scheduler: tick done"))
    assert summary.args == {"Closed": 1, "TieBreak": 0, "Cancelled": 1, "Unchanged": 0, "Failed": 0}
    assert not hasattr(summary, "RequestId")
    cancelled = _only(logs("Game session %(SessionId)s cancelled: nobody accepted"))
    assert cancelled.args == {"SessionId": cancelling["id"]}
    assert cancelled.DeadlineExpired is True


async def test_scheduler_counts_failures(client, poll_session, logs, monkeypatch):  # noqa: F811
    from app.services import game_session_service
    from app.services.deadline_scheduler import reconcile_expired_sessions

    s = await poll_session(deadline=_day(1))
    await _expire_deadline(s["id"])

    async def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(game_session_service, "check_and_close_session", broken)

    await reconcile_expired_sessions()

    failure = _only(logs("deadline scheduler: reconcile failed"))
    assert failure.args == {"SessionId": s["id"]}
    assert failure.exc_info is not None
    assert _only(logs("deadline scheduler: tick done")).args["Failed"] == 1


# --- login ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reason", "identifier", "password", "verified", "status"),
    [
        ("unknown user", f"nobody@{EMAIL_DOMAIN}", DEFAULT_PASSWORD, True, 401),
        ("wrong password", "user", "wrong-" + DEFAULT_PASSWORD, True, 401),
        ("email not verified", "user", DEFAULT_PASSWORD, False, 403),
    ],
)
async def test_failed_login_logs_reason_and_user_id(
    client, make_user, logs, reason, identifier, password, verified, status
):
    if verified:
        user = await make_user()
        user_id = user.id
        email = user.email
    else:
        email = f"anna@{EMAIL_DOMAIN}"
        response = await client.post(
            "/api/auth/register",
            json={"email": email, "password": DEFAULT_PASSWORD, "nickname": "anna"},
        )
        assert response.status_code == 200, response.text
        from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository

        user_id = str((await PostgresUserRepository().get_by_email(email)).id)
    if identifier == "user":
        identifier = email

    response = await client.post("/api/auth/login", json={"identifier": identifier, "password": password})

    assert response.status_code == status
    record = _only(logs("Login failed: %(Reason)s"))
    assert record.levelno == logging.WARNING
    assert record.args == {"Reason": reason}
    if reason == "unknown user":
        assert not hasattr(record, "TargetUserId")
    else:
        assert record.TargetUserId == user_id
    _no_email(record)


# --- email --------------------------------------------------------------------------------


async def test_sent_email_is_logged_by_type(client, logs):
    response = await client.post(
        "/api/auth/register",
        json={"email": f"anna@{EMAIL_DOMAIN}", "password": DEFAULT_PASSWORD, "nickname": "anna"},
    )

    assert response.status_code == 200
    record = _only(logs("Email %(EmailType)s sent"))
    assert record.args == {"EmailType": "welcome"}
    _no_email(record)


async def test_failed_invite_email_is_logged_not_swallowed(client, make_user, make_group, monkeypatch, logs):
    """It used to be `except Exception: pass`."""
    from app.services.email_services import EmailService

    admin = await make_user()
    invitee = await make_user()
    group = await make_group(admin)

    def failing_send(self, *, to, subject, html):
        raise RuntimeError(f"Resend rejected {to}")

    monkeypatch.setattr(EmailService, "_send", failing_send)

    response = await client.post(
        f"/api/playgroups/{group['id']}/direct-invite",
        json={"identifier": invitee.nickname},
        headers=admin.headers,
    )

    assert response.status_code == 200, response.text
    record = _only(logs("Email %(EmailType)s to user %(RecipientId)s failed"))
    assert record.levelno == logging.ERROR
    assert record.args == {"EmailType": "group_invite", "RecipientId": invitee.id}
    assert record.exc_info is not None
    assert "RuntimeError: Resend rejected [EMAIL]" in record.exc_text
    _no_email(record)


# --- BGG import -----------------------------------------------------------------------------


async def test_bgg_import_job_logs_start_failures_and_counters(make_user, monkeypatch, logs):
    from app.api import bgg_router

    user = await make_user()
    collection = (
        b'<items><item objectid="13"><name>Catan</name></item>'
        b'<item objectid="822"><name>Carcassonne</name></item><item/></items>'
    )

    async def fetch_collection(client, username):
        return collection

    async def failing_batch(client, ids):
        raise httpx.ConnectError("bgg down")

    monkeypatch.setattr(bgg_router, "_fetch_bgg_collection", fetch_collection)
    monkeypatch.setattr(bgg_router, "_fetch_bgg_things_batch", failing_batch)
    monkeypatch.setattr(bgg_router, "BGG_IMPORT_THROTTLE_SECONDS", 0)
    await _start_job(user.id)

    await bgg_router._run_collection_import(user.id, "some-bgg-user")

    assert _only(logs("BGG import job started")).args == {"UserId": user.id}
    batch = _only(logs("BGG import: batch of"))
    assert batch.args == {"Count": 2, "Error": "ConnectError: bgg down"}
    assert batch.BggIds == ["13", "822"]
    done = _only(logs("BGG import job for user %(UserId)s done"))
    assert done.args == {"UserId": user.id, "Total": 3, "Imported": 0, "Skipped": 0, "Errors": 3}
    assert "some-bgg-user" not in " ".join(r.getMessage() for r in logs("BGG"))


async def _start_job(user_id: str) -> None:
    """The row of a running import, as POST /import-collection/start makes it (F4-06)."""
    assert await PostgresImportJobRepository().start(uuid.UUID(user_id)) is not None


async def test_bgg_import_job_failure_is_logged_with_traceback(make_user, monkeypatch, logs):
    from app.api import bgg_router

    user = await make_user()

    async def fetch_collection(client, username):
        return b"<not xml"

    monkeypatch.setattr(bgg_router, "_fetch_bgg_collection", fetch_collection)
    await _start_job(user.id)

    await bgg_router._run_collection_import(user.id, "some-bgg-user")

    record = _only(logs("BGG import job for user %(UserId)s failed"))
    assert record.exc_info is not None
    job = await PostgresImportJobRepository().get(uuid.UUID(user.id))
    assert job is not None and job.status == "error"


# --- Google Calendar --------------------------------------------------------------------------


def test_calendar_api_failure_has_operation_user_and_status(logs):
    import uuid

    from app.helpers.google_calendar_service import _log_api_failure

    user_id, session_id = uuid.uuid4(), uuid.uuid4()
    response = httpx.Response(500, text="backend error")

    _log_api_failure("event upsert", user_id, response, session_id)

    record = _only(logs("Google Calendar %(Operation)s failed"))
    assert record.args == {"Operation": "event upsert", "TargetUserId": str(user_id), "StatusCode": 500}
    assert record.SessionId == str(session_id)
    assert record.Response == "backend error"


async def test_calendar_transport_error_does_not_log_the_url(monkeypatch, logs):
    from app.helpers import google_calendar_service

    async def unreachable(self, method, url, **kwargs):
        raise httpx.ConnectError("no route to host")

    monkeypatch.setattr(httpx.AsyncClient, "request", unreachable)

    result = await google_calendar_service._api(
        "GET", "https://www.googleapis.com/calendar/v3/calendars/secret-calendar-id/events", "token"
    )

    assert result is None
    record = _only(logs("Google Calendar transport error"))
    assert record.args == {"Method": "GET", "Error": "ConnectError: no route to host"}
    assert "secret-calendar-id" not in record.getMessage()


async def test_invalidated_credentials_are_logged(make_user, logs):
    import uuid

    from app.helpers.google_calendar_service import _invalidate_credentials
    from app.repositories.postgresqldb.postgres_oauth_token_repository import (
        PostgresOAuthTokenRepository,
    )
    from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository

    api_user = await make_user()
    user = await PostgresUserRepository().get_by_id(uuid.UUID(api_user.id))

    await _invalidate_credentials(user, PostgresUserRepository(), PostgresOAuthTokenRepository())

    record = _only(logs("Google Calendar disconnected"))
    assert record.args == {"TargetUserId": api_user.id}
