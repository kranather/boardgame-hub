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
# Unit of work for FastAPI routes (F4-01)
# ---------------------------------------------------------------------------
async def get_request_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: one AsyncSession (one transaction) per request.

    Every repository obtained through ``app.dependencies`` in the same request
    shares this session, so a multi-step flow (register, delete a group and
    its sessions, vote and close) is committed as a whole or not at all.

    Any exception raised by the endpoint, ``HTTPException`` included, rolls
    back every write of the request. FastAPI (0.106+) runs this exit code
    after the endpoint has returned and before the response is sent, so the
    client never sees a success for data that failed to commit, and
    background tasks cannot use this session: they get standalone
    repositories instead (see ``app.dependencies``).
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise


# ---------------------------------------------------------------------------
# Standalone transactions (scheduler, background tasks, scripts)
# ---------------------------------------------------------------------------
@asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager that provides a transactional AsyncSession.
    Commits on success, rolls back on any exception.
 
    Used by standalone repositories (one transaction per call) and by code
    that needs its own unit of work outside a request, e.g. one scheduler
    tick per session:
        async with get_db_session() as session:
            repo = PostgresGameSessionsRepository(session)
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise