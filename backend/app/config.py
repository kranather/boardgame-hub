import os

JWT_SECRET = os.environ.get('JWT_SECRET', '...')
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24
BGG_URL = "https://boardgamegeek.com/xmlapi2/collection"

# BGG API Configuration
BGG_API_TOKEN = os.environ.get('BGG_API_TOKEN', '')