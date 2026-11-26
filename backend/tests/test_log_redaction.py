"""No secrets or personal data in the logs (F7-04, docs/LOGGING.md).

Regressions:
- uvicorn's access log printed the full URL, so the email verification token,
  the calendar feed token and the Google OAuth code ended up in journald;
- the Google id_token verifier logged google-auth's message, which for a
  malformed token contains the whole token.
"""
import logging

import pytest

from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN, extract_verification_token


@pytest.fixture(autouse=True)
def _app_logging():
    # importing the app installs the redaction, as under uvicorn
    import server  # noqa: F401


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("GET /api/auth/verify-email?token=abc123 HTTP/1.1", "abc123"),
        ("/api/calendars/feed.ics?token=s3cr3t&x=1", "s3cr3t"),
        ("/api/auth/google/callback?state=st4te&code=4/0Ab-code", "4/0Ab-code"),
        ("Authorization: Bearer opaque-token-value", "opaque-token-value"),
        ("jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl here", "eyJhbGciOiJIUzI1NiJ9"),
        ("google ya29.a0AfH6SMB-access", "ya29.a0AfH6SMB-access"),
        ("refresh 1//0g-refresh-token", "1//0g-refresh-token"),
        ("could not send to Mario.Rossi+test@example.co.uk", "Mario.Rossi+test@example.co.uk"),
    ],
)
def test_redact_removes_secrets(text, secret):
    from app.log_redaction import redact

    assert secret not in redact(text)


def test_redact_keeps_ordinary_text():
    from app.log_redaction import redact

    text = "deadline scheduler: reconciling 3 expired session(s) for user 42"
    assert redact(text) == text


def test_uvicorn_access_log_hides_query_tokens(caplog):
    """The access log keeps method, path and status, but not the token."""
    from uvicorn.logging import AccessFormatter

    caplog.set_level(logging.INFO, logger="uvicorn.access")
    logging.getLogger("uvicorn.access").info(
        '%s - "%s %s HTTP/%s" %d',
        "192.168.1.10:51234", "GET", "/api/calendars/feed.ics?token=feed-secret", "1.1", 200,
    )

    record = caplog.records[-1]
    line = AccessFormatter('%(client_addr)s - "%(request_line)s" %(status_code)s').format(record)
    assert "feed-secret" not in line
    assert "GET /api/calendars/feed.ics?token=[REDACTED]" in line
    assert line.endswith(" 200 OK")


def test_exception_tracebacks_are_redacted(caplog):
    caplog.set_level(logging.INFO)
    email = f"anna@{EMAIL_DOMAIN}"
    try:
        raise RuntimeError(f"Resend rejected the recipient {email}")
    except RuntimeError:
        logging.getLogger("app.test").exception("Failed to send verification email")

    assert "Failed to send verification email" in caplog.text
    assert "RuntimeError" in caplog.text
    assert email not in caplog.text


async def test_auth_flow_logs_no_password_token_or_email(client, sent_emails, monkeypatch, caplog):
    """Register (with a failing email), resend, verify, wrong and right login."""
    from app.api import auth_router
    from app.services.email_services import EmailService

    caplog.set_level(logging.INFO)
    caplog.set_level(logging.DEBUG, logger="app")
    monkeypatch.setattr(auth_router, "RESEND_COOLDOWN_SECONDS", 0)
    email = f"anna@{EMAIL_DOMAIN}"

    real_send = EmailService._send

    def failing_send(self, *, to, subject, html):
        # external services often echo the recipient in their errors
        raise RuntimeError(f"Resend rejected {to}")

    monkeypatch.setattr(EmailService, "_send", failing_send)
    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": DEFAULT_PASSWORD, "nickname": "anna"},
    )
    assert response.status_code == 200, response.text
    assert "Failed to send verification email" in caplog.text

    monkeypatch.setattr(EmailService, "_send", real_send)
    response = await client.post("/api/auth/resend-verification", json={"email": email})
    assert response.status_code == 200, response.text
    verification_token = extract_verification_token(sent_emails, email)

    response = await client.get("/api/auth/verify-email", params={"token": verification_token})
    assert response.status_code == 302, response.text

    response = await client.post(
        "/api/auth/login", json={"identifier": email, "password": "wrong-" + DEFAULT_PASSWORD}
    )
    assert response.status_code == 401, response.text
    response = await client.post(
        "/api/auth/login", json={"identifier": email, "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200, response.text
    jwt = response.json()["access_token"]

    response = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {jwt}"})
    assert response.status_code == 200, response.text

    logged = caplog.text
    for secret in (DEFAULT_PASSWORD, jwt, verification_token, email):
        assert secret not in logged


def test_malformed_google_id_token_is_not_logged(monkeypatch, caplog):
    import google.auth.jwt
    from fastapi import HTTPException

    from app.helpers import google_oauth_verifier

    def decode_without_network(token, *args, **kwargs):
        # the real parsing step of google-auth, without fetching the certs
        return google.auth.jwt.decode(token, verify=False)

    monkeypatch.setattr(
        google_oauth_verifier.google_id_token, "verify_oauth2_token", decode_without_network
    )
    caplog.set_level(logging.INFO)
    raw = "only-one-dot.not-a-jwt-but-still-secret"

    with pytest.raises(HTTPException) as error:
        google_oauth_verifier.verify_google_id_token(raw)

    assert error.value.status_code == 401
    assert "Google id_token verification failed" in caplog.text
    assert "not-a-jwt-but-still-secret" not in caplog.text
