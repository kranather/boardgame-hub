"""Case-insensitive emails (F1-09).

Regression: registration stored emails as typed while Google sign-in looks
users up by the lowercase address, creating duplicate accounts; email login
and direct invites by email were case-sensitive.
"""
from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN, extract_verification_token


async def _register(client, email: str, nickname: str):
    return await client.post(
        "/api/auth/register",
        json={"email": email, "password": DEFAULT_PASSWORD, "nickname": nickname},
    )


async def test_email_is_stored_lowercase_and_login_ignores_case(client, sent_emails):
    typed = f"Mario.Rossi@{EMAIL_DOMAIN.upper()}"
    assert (await _register(client, typed, "mario")).status_code == 200

    # The verification email goes to the normalized address
    stored = typed.lower()
    token = extract_verification_token(sent_emails, stored)
    assert (await client.get("/api/auth/verify-email", params={"token": token})).status_code == 302

    for identifier in (stored, typed, stored.upper()):
        response = await client.post(
            "/api/auth/login", json={"identifier": identifier, "password": DEFAULT_PASSWORD}
        )
        assert response.status_code == 200, (identifier, response.text)
        assert response.json()["user"]["email"] == stored


async def test_registering_same_email_with_other_case_is_rejected(client, make_user):
    user = await make_user()

    response = await _register(client, user.email.upper(), "someoneelse")

    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"


async def test_repository_lookup_is_case_insensitive(make_user):
    from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository

    user = await make_user()

    found = await PostgresUserRepository().get_by_email(f"  {user.email.upper()} ")

    assert found is not None and str(found.id) == user.id


async def test_direct_invite_by_email_ignores_case(client, make_user, make_group):
    admin = await make_user()
    invitee = await make_user()
    group = await make_group(admin)

    response = await client.post(
        f"/api/playgroups/{group['id']}/direct-invite",
        json={"identifier": invitee.email.upper()},
        headers=admin.headers,
    )
    assert response.status_code == 200, response.text

    response = await client.get("/api/notifications/", headers=invitee.headers)
    assert [n["notification_type"] for n in response.json()] == ["group_invite"]
