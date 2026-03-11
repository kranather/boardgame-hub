import os

# JWT Configuration
JWT_SECRET = os.environ.get("JWT_SECRET", "...")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

# BGG API Configuration
BGG_URL_COLLECTION = "https://boardgamegeek.com/xmlapi2/collection"
BGG_URL_SEARCH = "https://boardgamegeek.com/xmlapi2/search"
BGG_URL_THING = "https://boardgamegeek.com/xmlapi2/thing"
BGG_API_TOKEN = os.environ.get("BGG_API_TOKEN", "")
