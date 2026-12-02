"""A Google token that cannot be decrypted counts as no token.

Regression: a token encrypted with another key (a restored database, a rotated
key) made `OAuthTokenRepository.get` raise `InvalidToken`: the calendar and
the account deletion failed with a 500.
"""
import logging

import pytest
from cryptography.fernet import Fernet

from app.helpers import google_calendar_service, token_crypto
from app.repositories.postgresqldb.postgres_oauth_token_repository import (
    PostgresOAuthTokenRepository,
)
import uuid


def _key() -> str:
    return Fernet.generate_key().decode()


@pytest.fixture
def old_key(monkeypatch):
    """The key the stored tokens were encrypted with."""
    key = _key()
    monkeypatch.setattr(token_crypto, "TOKEN_ENCRYPTION_KEY", key)
    return key


async def _store_token_then_change_key(monkeypatch, user_id: str):
    repo = PostgresOAuthTokenRepository()
    await repo.upsert(
        user_id=uuid.UUID(user_id), provider="google", refresh_token="refresh", access_token="access"
    )
    monkeypatch.setattr(token_crypto, "TOKEN_ENCRYPTION_KEY", _key())
    return repo


async def test_a_readable_token_is_returned(client, make_user, old_key):
    user = await make_user()
    repo = PostgresOAuthTokenRepository()
    await repo.upsert(user_id=uuid.UUID(user.id), provider="google", refresh_token="refresh")

    token = await repo.get(uuid.UUID(user.id), "google")

    assert token is not None and token.refresh_token == "refresh"


async def test_an_unreadable_token_is_no_token_and_is_logged(client, make_user, old_key, monkeypatch, caplog):
    user = await make_user()
    repo = await _store_token_then_change_key(monkeypatch, user.id)
    caplog.set_level(logging.WARNING)

    token = await repo.get(uuid.UUID(user.id), "google")

    assert token is None
    [record] = [r for r in caplog.records if "cannot be decrypted" in str(r.msg)]
    assert record.args["TargetUserId"] == user.id
    # no token, no key in the log
    assert "refresh" not in record.getMessage()


async def test_a_missing_key_is_still_an_error(client, make_user, old_key, monkeypatch):
    user = await make_user()
    repo = await _store_token_then_change_key(monkeypatch, user.id)
    monkeypatch.setattr(token_crypto, "TOKEN_ENCRYPTION_KEY", "")

    with pytest.raises(RuntimeError):
        await repo.get(uuid.UUID(user.id), "google")


async def test_revoking_an_unreadable_token_does_nothing(client, make_user, old_key, monkeypatch):
    user = await make_user()
    repo = await _store_token_then_change_key(monkeypatch, user.id)

    # must not raise, and must not call Google
    await google_calendar_service.revoke_google_access(uuid.UUID(user.id), repo)


async def test_the_account_can_be_deleted_with_an_unreadable_token(client, make_user, old_key, monkeypatch):
    user = await make_user()
    await _store_token_then_change_key(monkeypatch, user.id)

    response = await client.request(
        "DELETE",
        "/api/users/me",
        json={"confirm_nickname": user.nickname},
        headers=user.headers,
    )

    assert response.status_code == 200, response.text
