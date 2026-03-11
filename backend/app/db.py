import os
from pathlib import Path
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

# todo: insert for .env not found

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / ".env")
print(os.environ.get("MONGO_URL"))
mongo_url = os.environ.get("MONGO_URL")
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get("DB_NAME")]
