"""Symmetric encryption for sensitive tokens stored at rest.

Used for OAuth refresh tokens persisted in the `oauth_tokens` table. The
Fernet key lives in TOKEN_ENCRYPTION_KEY (urlsafe base64, 32 bytes) —
generate one with:

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

Rotating the key requires re-encrypting every row; for now the key is
expected to be stable.
"""
from cryptography.fernet import Fernet

from app.config import TOKEN_ENCRYPTION_KEY


def _fernet() -> Fernet:
    if not TOKEN_ENCRYPTION_KEY:
        raise RuntimeError(
            "TOKEN_ENCRYPTION_KEY is not set — cannot encrypt/decrypt tokens"
        )
    return Fernet(TOKEN_ENCRYPTION_KEY.encode("ascii"))


def encrypt_token(plaintext: str) -> bytes:
    return _fernet().encrypt(plaintext.encode("utf-8"))


def decrypt_token(ciphertext: bytes) -> str:
    return _fernet().decrypt(ciphertext).decode("utf-8")
