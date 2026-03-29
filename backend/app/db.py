import os
from pathlib import Path
from dotenv import load_dotenv

from contextlib import asynccontextmanager
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# todo: insert for .env not found

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / ".env")

# PostgresSql

# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
# asyncpg is used as the async driver — note the "postgresql+asyncpg://" prefix
DATABASE_URL_APP = os.environ["DATABASE_URL_APP"]  # e.g. postgresql+asyncpg://user:pass@localhost/dbname
 
engine = create_async_engine(
    DATABASE_URL_APP,
    echo=False,   # set to True locally if you want to see the generated SQL in the console
    pool_size=10,
    max_overflow=20,
) 
# ---------------------------------------------------------------------------
# Session factory
# ---------------------------------------------------------------------------
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # keeps ORM objects usable after commit without re-querying
)
 
 
# ---------------------------------------------------------------------------
# Dependency for FastAPI routes
# ---------------------------------------------------------------------------
@asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager that provides a transactional AsyncSession.
    Commits on success, rolls back on any exception.
 
    Usage in a repository:
        async with get_db_session() as session:
            session.add(...)
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise