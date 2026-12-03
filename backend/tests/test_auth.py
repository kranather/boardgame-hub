from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN, extract_verification_token


async def test_register_verify_and_login(client, sent_emails):
    email = f"alice@{EMAIL_DOMAIN}"

    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": DEFAULT_PASSWORD, "nickname": "alice"},
    )
    assert response.status_code == 200, response.text

    # Not verified yet: login is refused (403 only because the password is right, F1-14)
    response = await client.post(
        "/api/auth/login", json={"identifier": email, "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 403

    # Exactly one welcome email with a verification link
    assert [m.to for m in sent_emails] == [email]
    token = extract_verification_token(sent_emails, email)

    response = await client.get("/api/auth/verify-email", params={"token": token})
    assert response.status_code == 302
    assert response.headers["location"] == "http://app.test/auth"

    # The token is single-use
    response = await client.get("/api/auth/verify-email", params={"token": token})
    assert response.status_code == 404

    response = await client.post(
        "/api/auth/login", json={"identifier": email, "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200, response.text
    access_token = response.json()["access_token"]

    response = await client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {access_token}"}
    )
    assert response.status_code == 200
    me = response.json()
    assert me["email"] == email
    assert me["nickname"] == "alice"
    assert "password_hash" not in me


async def test_login_with_nickname_is_case_insensitive(client, make_user):
    user = await make_user(nickname="BobTheGamer")

    response = await client.post(
        "/api/auth/login",
        json={"identifier": "bobthegamer", "password": user.password},
    )

    assert response.status_code == 200, response.text
    assert response.json()["user"]["id"] == user.id


async def test_login_wrong_password(client, make_user):
    user = await make_user()

    response = await client.post(
        "/api/auth/login", json={"identifier": user.email, "password": "wrong-password-123"}
    )

    assert response.status_code == 401


async def test_me_requires_authentication(client):
    response = await client.get("/api/auth/me")

    assert response.status_code == 401


async def test_register_rejects_short_password(client):
    response = await client.post(
        "/api/auth/register",
        json={"email": f"carol@{EMAIL_DOMAIN}", "password": "short", "nickname": "carol"},
    )

    assert response.status_code == 400


async def test_registration_closed_refuses_before_anything_else(client, sent_emails, monkeypatch):
    """With REGISTRATION_ENABLED off the endpoint answers 403 and creates nothing
    (the form hidden in the frontend does not close it, Q6)."""
    from app.api import auth_router

    payload = {"email": f"closed@{EMAIL_DOMAIN}", "password": DEFAULT_PASSWORD, "nickname": "closeduser"}
    monkeypatch.setattr(auth_router, "REGISTRATION_ENABLED", False)

    response = await client.post("/api/auth/register", json=payload)

    assert response.status_code == 403
    assert response.json()["detail"] == "Registration is closed"
    assert sent_emails == []

    # nothing was created: once open, the same data registers
    monkeypatch.setattr(auth_router, "REGISTRATION_ENABLED", True)
    assert (await client.post("/api/auth/register", json=payload)).status_code == 200
