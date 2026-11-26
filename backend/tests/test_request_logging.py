"""Request log, RequestId and unhandled errors (F7-02, docs/LOGGING.md)."""
import logging
import uuid

import pytest

from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN


@pytest.fixture
def request_logs(caplog):
    caplog.set_level(logging.INFO)

    def _records():
        return [r for r in caplog.records if r.name == "app.requests" and r.msg.startswith("HTTP ")]

    return _records


def _only(records):
    assert len(records) == 1, [r.getMessage() for r in records]
    return records[0]


async def test_authenticated_request_is_logged(client, make_user, request_logs):
    user = await make_user()
    request_logs_before = len(request_logs())

    response = await client.get("/api/auth/me", headers=user.headers)

    assert response.status_code == 200
    record = _only(request_logs()[request_logs_before:])
    assert record.levelno == logging.INFO
    assert record.args["Method"] == "GET"
    assert record.args["Path"] == "/api/auth/me"
    assert record.args["StatusCode"] == 200
    assert record.args["ElapsedMs"] >= 0
    assert record.UserId == user.id
    assert record.RequestId == response.headers["X-Request-ID"]
    assert record.getMessage().startswith("HTTP GET /api/auth/me responded 200 in ")


async def test_path_is_the_route_template(client, make_user, request_logs):
    user = await make_user()
    before = len(request_logs())

    response = await client.get(f"/api/users/{user.id}", headers=user.headers)

    assert response.status_code == 200
    record = _only(request_logs()[before:])
    assert record.args["Path"] == "/api/users/{user_id}"
    assert user.id not in record.getMessage()


async def test_query_string_and_tokens_never_in_path(client, request_logs):
    response = await client.get("/api/calendars/feed.ics", params={"token": "feed-secret"})

    assert response.status_code >= 400
    record = _only(request_logs())
    assert record.args["Path"] == "/api/calendars/feed.ics"
    assert record.levelno == logging.WARNING
    assert not hasattr(record, "UserId")
    assert "feed-secret" not in record.getMessage()


async def test_unknown_url_is_a_warning_without_query(client, request_logs):
    response = await client.get("/api/nothing-here?x=1")

    assert response.status_code == 404
    record = _only(request_logs())
    assert record.levelno == logging.WARNING
    assert record.args["Path"] == "/api/nothing-here"


async def test_health_is_not_logged(client, request_logs):
    response = await client.get("/api/health")

    assert response.status_code == 200
    assert request_logs() == []


async def test_incoming_request_id_is_reused(client, request_logs):
    response = await client.get("/api/", headers={"X-Request-ID": "proxy-1234.abc"})

    assert response.headers["X-Request-ID"] == "proxy-1234.abc"
    assert _only(request_logs()).RequestId == "proxy-1234.abc"


@pytest.mark.parametrize("bad", ["has spaces", "x" * 65, "new\nline", "évil"])
async def test_unsafe_request_id_is_replaced(client, bad):
    response = await client.get("/api/", headers={"X-Request-ID": bad.encode("utf-8")})

    request_id = response.headers["X-Request-ID"]
    assert request_id != bad
    uuid.UUID(hex=request_id)


async def test_every_log_of_the_request_has_its_request_id(client, monkeypatch, caplog):
    from app.services.email_services import EmailService

    def failing_send(self, *, to, subject, html):
        raise RuntimeError("Resend is down")

    monkeypatch.setattr(EmailService, "_send", failing_send)
    caplog.set_level(logging.INFO)

    response = await client.post(
        "/api/auth/register",
        json={"email": f"anna@{EMAIL_DOMAIN}", "password": DEFAULT_PASSWORD, "nickname": "anna"},
    )

    assert response.status_code == 200
    [failure] = [r for r in caplog.records if r.getMessage() == "Failed to send verification email"]
    assert failure.RequestId == response.headers["X-Request-ID"]


async def test_log_outside_requests_has_no_request_id(caplog):
    caplog.set_level(logging.INFO)
    logging.getLogger("app.test").info("background job")

    assert not hasattr(caplog.records[-1], "RequestId")


async def test_unhandled_error_is_logged_once_with_request_id(client, make_user, monkeypatch, caplog):
    from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository

    user = await make_user()

    async def broken(self, *args, **kwargs):
        raise RuntimeError("database exploded")

    monkeypatch.setattr(PostgresUserRepository, "get_by_id", broken)
    caplog.set_level(logging.INFO)

    response = await client.get("/api/auth/me", headers=user.headers)

    # same generic answer as before
    assert response.status_code == 500
    assert response.text == "Internal Server Error"
    request_id = response.headers["X-Request-ID"]

    [error] = [r for r in caplog.records if r.getMessage().startswith("Unhandled error")]
    assert error.levelno == logging.ERROR
    assert error.getMessage() == "Unhandled error on GET /api/auth/me"
    assert error.exc_info and error.exc_info[0] is RuntimeError
    assert error.RequestId == request_id

    [request] = [
        r for r in caplog.records
        if r.name == "app.requests" and r.msg.startswith("HTTP ") and r.args["StatusCode"] == 500
    ]
    assert request.levelno == logging.ERROR
    assert request.args["StatusCode"] == 500
    # the traceback is logged once: uvicorn does not see the exception
    assert len([r for r in caplog.records if r.exc_info]) == 1


async def test_server_error_keeps_cors_headers(client, make_user, monkeypatch):
    """The browser can read the 500 (and its X-Request-ID)."""
    from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository

    user = await make_user()

    async def broken(self, *args, **kwargs):
        raise RuntimeError("database exploded")

    monkeypatch.setattr(PostgresUserRepository, "get_by_id", broken)

    response = await client.get(
        "/api/auth/me", headers={**user.headers, "Origin": "http://app.test"}
    )

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == "http://app.test"
    assert "X-Request-ID" in response.headers["access-control-expose-headers"]


def test_seq_template_has_named_properties():
    from app.logging_config import message_template

    template, props = message_template(
        "HTTP %(Method)s %(Path)s responded %(StatusCode)d in %(ElapsedMs).1f ms",
        {"Method": "GET", "Path": "/api/users/{user_id}", "StatusCode": 200, "ElapsedMs": 1.5},
    )

    assert template == "HTTP {Method} {Path} responded {StatusCode} in {ElapsedMs} ms"
    assert props == {"Method": "GET", "Path": "/api/users/{user_id}", "StatusCode": 200, "ElapsedMs": 1.5}


def test_uvicorn_access_log_is_off():
    from app.logging_config import LoggingSettings, configure_logging

    configure_logging(LoggingSettings())

    assert not logging.getLogger("uvicorn.access").isEnabledFor(logging.INFO)
