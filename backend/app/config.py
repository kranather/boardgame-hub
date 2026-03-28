import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / ".env")
# Configuration
APP_URL = os.environ.get("APP_URL")
API_URL = os.environ.get("API_URL")
HAVEIBEENPWNED_URL = os.environ.get("HAVEIBEENPWNED_URL")
ENVIRONMENT = os.environ.get("ENVIRONMENT")

# JWT Configuration
JWT_SECRET = os.environ.get("JWT_SECRET", "...")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

# BGG API Configuration
BGG_URL_COLLECTION = "https://boardgamegeek.com/xmlapi2/collection"
BGG_URL_SEARCH = "https://boardgamegeek.com/xmlapi2/search"
BGG_URL_THING = "https://boardgamegeek.com/xmlapi2/thing"
BGG_API_TOKEN = os.environ.get("BGG_API_TOKEN", "")

#email
EMAIL_API_TOKEN = os.environ.get("EMAIL_API_TOKEN")
SENDER_EMAIL_FROM = os.environ.get("SENDER_EMAIL_FROM")
TOKEN_EXPIRY_HOURS: int = int(os.environ.get("TOKEN_EXPIRY_HOURS", 24))