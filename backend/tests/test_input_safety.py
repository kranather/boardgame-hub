"""User-provided text in emails and input validation (F1-13).

Regression: nicknames and group names were interpolated raw into HTML
emails, so a user could inject links/markup into emails sent to others.
"""
import pytest

from tests.conftest import DEFAULT_PASSWORD, EMAIL_DOMAIN

EVIL = '<a href="https://evil.example">Claim prize</a>'


# ---------------------------------------------------------------------------
# Email rendering
# ---------------------------------------------------------------------------

async def test_welcome_email_escapes_nickname(sent_emails):
    from app.services.email_services import EmailService

    await EmailService().send_welcome_email(
        to="x@example.com", nickname=EVIL, verification_url="https://api.test/v?token=a&b=1"
    )

    [mail] = sent_emails
    assert "<a href=\"https://evil.example\">" not in mail.html
    assert "&lt;a href=&quot;https://evil.example&quot;&gt;" in mail.html
    assert 'href="https://api.test/v?token=a&amp;b=1"' in mail.html


async def test_invite_emails_escape_names_and_keep_subjects_on_one_line(sent_emails):
    from app.services.email_services import EmailService

    service = EmailService()
    await service.send_group_invite_email(to="x@example.com", group_name=f"{EVIL}\r\nBcc: a@b.c", invited_by=EVIL)
    await service.send_group_invite_response_email(
        to="x@example.com", invitee_nickname=f"{EVIL}\n", group_name=EVIL, accepted=True
    )

    for mail in sent_emails:
        assert "<a href" not in mail.html
        assert "&lt;a href" in mail.html
        assert "\n" not in mail.subject and "\r" not in mail.subject


async def test_direct_invite_email_escapes_group_name(client, make_user, sent_emails):
    admin = await make_user()
    invitee = await make_user()
    response = await client.post("/api/playgroups/", json={"name": EVIL}, headers=admin.headers)
    assert response.status_code == 200, response.text
    group_id = response.json()["id"]
    sent_emails.clear()

    response = await client.post(
        f"/api/playgroups/{group_id}/direct-invite",
        json={"identifier": invitee.nickname},
        headers=admin.headers,
    )

    assert response.status_code == 200, response.text
    [mail] = sent_emails
    assert mail.to == invitee.email
    assert "<a href" not in mail.html
    assert "&lt;a href=&quot;https://evil.example&quot;&gt;" in mail.html


# ---------------------------------------------------------------------------
# Nickname rules
# ---------------------------------------------------------------------------

async def _register(client, nickname: str):
    return await client.post(
        "/api/auth/register",
        json={"email": f"user{abs(hash(nickname))}@{EMAIL_DOMAIN}", "password": DEFAULT_PASSWORD, "nickname": nickname},
    )


@pytest.mark.parametrize(
    "nickname",
    ["ab", "a" * 31, "bad nick", "mario@home", "<script>", "", "tab\tname", "line\nbreak"],
)
async def test_invalid_nicknames_are_rejected(client, nickname):
    response = await _register(client, nickname)

    assert response.status_code == 400
    assert response.json()["detail"].startswith("Nickname must be 3-30 characters")


@pytest.mark.parametrize("nickname", ["Élodie_42", "mario.rossi", "bob-the-gamer", "abc", "x" * 30])
async def test_valid_nicknames_are_accepted(client, nickname):
    response = await _register(client, nickname)

    assert response.status_code == 200, response.text


async def test_nickname_is_trimmed(client):
    response = await _register(client, "  trimmed_nick  ")
    assert response.status_code == 200, response.text

    duplicate = await _register(client, "trimmed_nick")
    assert duplicate.status_code == 400
    assert duplicate.json()["detail"] == "Nickname already taken"


# ---------------------------------------------------------------------------
# Group name rules
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["", "   ", "x" * 61, "line\nbreak"])
async def test_invalid_group_names_are_rejected(client, make_user, name):
    admin = await make_user()

    response = await client.post("/api/playgroups/", json={"name": name}, headers=admin.headers)

    assert response.status_code == 400


async def test_group_name_is_trimmed_on_create_and_rename(client, make_user):
    admin = await make_user()
    response = await client.post("/api/playgroups/", json={"name": "  Friday  "}, headers=admin.headers)
    assert response.status_code == 200, response.text
    group = response.json()
    assert group["name"] == "Friday"

    response = await client.patch(
        f"/api/playgroups/{group['id']}", json={"name": "  Saturday "}, headers=admin.headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Saturday"

    response = await client.patch(
        f"/api/playgroups/{group['id']}", json={"name": "x" * 61}, headers=admin.headers
    )
    assert response.status_code == 400
