import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / ".env")

DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL is None:
    raise Exception("fix Database Url")
engine = create_async_engine(
    DATABASE_URL, echo=False  # metti True per vedere le query in console (utile in dev)
)

AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def get_db():
    """Dependency per FastAPI — fornisce la sessione e la chiude automaticamente"""
    async with AsyncSessionLocal() as session:
        yield session
