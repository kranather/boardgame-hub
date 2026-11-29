"""Email verification resilience (F1-12).

Regression: if sending the welcome email failed, registration returned a 500
after the user had already been created; the account stayed unverified, the
email could not be registered again and no new link could be requested.
"""
import pytest

from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN, extract_verification_token

GENERIC = (
    "If an account with this email exists and is not verified yet, "
    "a new verification email has been sent."
)


async def _register(client, email: str, nickname: str):
    return await client.post(
        "/api/auth/register",
        json={"email": email, "password": DEFAULT_PASSWORD, "nickname": nickname},
    )


async def _resend(client, email: str):
    return await client.post("/api/auth/resend-verification", json={"email": email})


async def _login(client, email: str):
    return await client.post(
        "/api/auth/login", json={"identifier": email, "password": DEFAULT_PASSWORD}
    )


@pytest.fixture
def failing_email(monkeypatch):
    from app.services.email_services import EmailService

    def _boom(self, **kwargs):
        raise RuntimeError("Resend is down")

    monkeypatch.setattr(EmailService, "_send", _boom)


@pytest.fixture
def no_cooldown(monkeypatch):
    from app.api import auth_router

    monkeypatch.setattr(auth_router, "RESEND_COOLDOWN_SECONDS", 0)


async def test_registration_succeeds_when_email_sending_fails(client, failing_email):
    response = await _register(client, f"anna@{EMAIL_DOMAIN}", "anna")

    assert response.status_code == 200, response.text


async def test_user_can_recover_after_failed_email(client, monkeypatch, sent_emails, no_cooldown):
    from app.services.email_services import EmailService

    email = f"anna@{EMAIL_DOMAIN}"
    original_send = EmailService._send

    def _boom(self, **kwargs):
        raise RuntimeError("Resend is down")

    monkeypatch.setattr(EmailService, "_send", _boom)
    assert (await _register(client, email, "anna")).status_code == 200
    monkeypatch.setattr(EmailService, "_send", original_send)  # email service is back

    response = await _resend(client, email)
    assert response.status_code == 200
    assert response.json()["message"] == GENERIC

    token = extract_verification_token(sent_emails, email)
    assert (await client.get("/api/auth/verify-email", params={"token": token})).status_code == 302
    assert (await _login(client, email)).status_code == 200


async def test_resend_invalidates_the_previous_link(client, sent_emails, no_cooldown):
    email = f"bruno@{EMAIL_DOMAIN}"
    await _register(client, email, "bruno")
    first_token = extract_verification_token(sent_emails, email)

    await _resend(client, email)
    second_token = extract_verification_token(sent_emails, email)

    assert second_token != first_token
    assert (await client.get("/api/auth/verify-email", params={"token": first_token})).status_code == 404
    assert (await client.get("/api/auth/verify-email", params={"token": second_token})).status_code == 302


async def test_resend_is_rate_limited_per_email(client, sent_emails):
    email = f"carla@{EMAIL_DOMAIN}"
    await _register(client, email, "carla")

    response = await _resend(client, email)

    assert response.status_code == 200
    assert response.json()["message"] == GENERIC
    assert len([m for m in sent_emails if m.to == email]) == 1  # only the welcome email


async def test_resend_reveals_nothing_about_accounts(client, make_user, sent_emails, no_cooldown):
    verified = await make_user()
    sent_before = len(sent_emails)

    for email in (verified.email, f"nobody@{EMAIL_DOMAIN}"):
        response = await _resend(client, email)
        assert response.status_code == 200
        assert response.json()["message"] == GENERIC

    assert len(sent_emails) == sent_before  # nothing sent for verified / unknown


async def test_resend_accepts_any_email_case(client, sent_emails, no_cooldown):
    email = f"dario@{EMAIL_DOMAIN}"
    await _register(client, email, "dario")

    await _resend(client, email.upper())

    assert len([m for m in sent_emails if m.to == email]) == 2


async def test_registering_again_an_unverified_email_points_to_resend(client):
    email = f"elena@{EMAIL_DOMAIN}"
    await _register(client, email, "elena")

    response = await _register(client, email, "elena2")

    assert response.status_code == 400
    assert "Request a new verification email" in response.json()["detail"]


async def test_resend_rejects_malformed_email(client):
    response = await _resend(client, "not-an-email")

    assert response.status_code == 422
