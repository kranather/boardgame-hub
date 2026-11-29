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


def verify_google_id_token(
    raw_id_token: str,
    expected_nonce: str | None = None,
) -> dict[str, Any]:
    """Cryptographic + policy verification of a Google id_token.

    expected_nonce:
      - Web OAuth flow (PKCE): the nonce generated in /login is passed in
        and must match the one Google echoes back (defence-in-depth against
        replay).
      - Mobile flow (native Google Sign-In via Capacitor): None. The native
        plugin does not accept a client-supplied nonce; we rely on
        signature + aud (the Web Client ID) + exp + email_verified.
    """
    try:
        claims = google_id_token.verify_oauth2_token(
            raw_id_token,
            _google_request,
            GOOGLE_CLIENT_ID,
            clock_skew_in_seconds=10,
        )
    except ValueError as exc:
        # google-auth puts the whole token in some messages
        # ("Wrong number of segments in token: b'...'")
        reason = str(exc).replace(raw_id_token, "[REDACTED]")
        _logger.warning("Google id_token verification failed: %s: %s", type(exc).__name__, reason)
        raise HTTPException(status_code=401, detail="Invalid Google token")

    if not claims.get("email"):
        raise HTTPException(status_code=401, detail="Invalid Google token")

    if not claims.get("email_verified"):
        raise HTTPException(status_code=401, detail="Google email not verified")

    if expected_nonce is not None:
        received_nonce = claims.get("nonce")
        if not received_nonce or received_nonce != expected_nonce:
            _logger.warning("Google id_token nonce mismatch")
            raise HTTPException(status_code=401, detail="Invalid Google token")

    return claims
