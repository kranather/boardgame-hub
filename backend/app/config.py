import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / ".env")
# Configuration
APP_URL = os.environ.get("APP_URL")
API_URL = os.environ.get("API_URL")
ENVIRONMENT = os.environ.get("ENVIRONMENT")

# Who can open an account with POST /auth/register. Closed unless the variable
# says otherwise (only development is open by default): hiding the form in the
# frontend is not enough, the endpoint is public (Q6). Signing in with Google
# creates an account too and is not affected.
REGISTRATION_ENABLED = os.environ.get(
    "REGISTRATION_ENABLED", "true" if ENVIRONMENT == "development" else "false"
).strip().lower() in ("1", "true", "yes", "on")

# Domain attribute for the auth cookie. In prod we serve the frontend and the
# API from different subdomains of the same site (e.g. boardgamehub.kranather.eu
# and api.kranather.eu): setting the cookie's Domain to the parent zone
# (".kranather.eu") makes it first-party for all subdomains, which sidesteps
# Safari ITP and third-party cookie blocking. Leave unset in development
# (single-host) — the browser will scope the cookie to the API host.
COOKIE_DOMAIN = os.environ.get("COOKIE_DOMAIN") or None

# JWT Configuration
# No usable default: outside development the app refuses to start without a
# real secret (a known default would let anyone forge tokens). The check runs
# when the server starts (check_required_settings, called by server.py), not
# when this module is imported: Alembic and scripts import the ORM models,
# which import this module, and must work without the app's secrets (F1-21).
_INSECURE_JWT_SECRETS = {"", "...", "changeme", "secret"}
JWT_SECRET = os.environ.get("JWT_SECRET", "")
if JWT_SECRET in _INSECURE_JWT_SECRETS and ENVIRONMENT == "development":
    JWT_SECRET = "development-only-insecure-jwt-secret"
JWT_ALGORITHM = "HS256"
# How long a login lasts (F5-10): the app renews it at every start
# (POST /auth/refresh), so only who does not open it for this long logs in again.
SESSION_DAYS: int = int(os.environ.get("SESSION_DAYS", 30))


def check_required_settings() -> None:
    """Refuse to start the server with an unusable configuration.

    Called once by server.py before the app is created."""
    if JWT_SECRET in _INSECURE_JWT_SECRETS:
        raise RuntimeError(
            "JWT_SECRET is not set (or uses a placeholder value). Set it in the "
            "environment, e.g. generated with: openssl rand -hex 32"
        )

# BGG API Configuration
BGG_URL_COLLECTION = "https://boardgamegeek.com/xmlapi2/collection"
BGG_URL_SEARCH = "https://boardgamegeek.com/xmlapi2/search"
BGG_URL_THING = "https://boardgamegeek.com/xmlapi2/thing"
BGG_API_TOKEN = os.environ.get("BGG_API_TOKEN", "")

#email
EMAIL_API_TOKEN = os.environ.get("EMAIL_API_TOKEN")
SENDER_EMAIL_FROM = os.environ.get("SENDER_EMAIL_FROM")
TOKEN_EXPIRY_HOURS: int = int(os.environ.get("TOKEN_EXPIRY_HOURS", 24))

# Google OAuth
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI", "http://localhost:8001/api/auth/google/callback")

# Google OAuth scopes requested at login.
# Must match exactly the scopes registered in Google Cloud Console.
#
# Basic identity (non-sensitive):
#   userinfo.email   → read the user's email address
#   userinfo.profile → read name, avatar and basic profile info
#
# Calendar (sensitive — user will see an extra consent step):
#   calendar.app.created → create and manage ONLY calendars created by this
#                          app; the app cannot read or write any other
#                          calendar the user owns. This is the narrowest scope
#                          that still lets us create our own dedicated
#                          "BoardGameHub - Sessions" calendar.
SCOPE_CALENDAR_APP_CREATED = "https://www.googleapis.com/auth/calendar.app.created"

GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    SCOPE_CALENDAR_APP_CREATED,
]

# Symmetric key (Fernet, urlsafe base64, 32 bytes) used to encrypt OAuth
# refresh tokens at rest. Generate with:
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
TOKEN_ENCRYPTION_KEY = os.environ.get("TOKEN_ENCRYPTION_KEY", "")
# Logging (F7-01, docs/LOGGING.md). Levels: DEBUG, INFO, WARNING, ERROR.
# Without SEQ_URL the logs go only to the console (journald on the servers).
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
SEQ_URL = os.environ.get("SEQ_URL", "").strip()
SEQ_API_KEY = os.environ.get("SEQ_API_KEY", "").strip()
SEQ_MIN_LEVEL = os.environ.get("SEQ_MIN_LEVEL", "INFO")
# Written by the pipeline (commit of the deployed code); "dev" in local.
APP_VERSION = os.environ.get("APP_VERSION", "").strip() or "dev"
