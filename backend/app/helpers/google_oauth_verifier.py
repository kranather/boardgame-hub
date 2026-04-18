"""End-to-end verification of a Google id_token (OIDC).

Uses google-auth for the cryptographic checks (RS256 signature against
Google's JWKS, iss/aud/exp claims). On top of that we apply the application
policy: `email_verified` must be true, and the `nonce` returned by Google
must match the one we sent in /authorize.
"""

import logging
from typing import Any

from fastapi import HTTPException
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.config import GOOGLE_CLIENT_ID

_logger = logging.getLogger(__name__)

# One Request() instance reused across calls: it keeps an HTTP session and the
# Google certs cache alive. Creating one per callback would defeat the cache
# and hit the JWKS endpoint on every login.
_google_request = google_requests.Request()


def verify_google_id_token(raw_id_token: str, expected_nonce: str) -> dict[str, Any]:
    try:
        claims = google_id_token.verify_oauth2_token(
            raw_id_token,
            _google_request,
            GOOGLE_CLIENT_ID,
            clock_skew_in_seconds=10,
        )
    except ValueError as exc:
        _logger.warning("Google id_token verification failed: %s", exc)
        raise HTTPException(status_code=401, detail="Token Google non valido")

    if not claims.get("email"):
        raise HTTPException(status_code=401, detail="Token Google non valido")

    if not claims.get("email_verified"):
        raise HTTPException(status_code=401, detail="Email Google non verificata")

    received_nonce = claims.get("nonce")
    if not received_nonce or received_nonce != expected_nonce:
        _logger.warning("Google id_token nonce mismatch")
        raise HTTPException(status_code=401, detail="Token Google non valido")

    return claims
