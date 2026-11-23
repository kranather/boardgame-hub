from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session


class PostgresRepository:
    """Base class of the PostgreSQL repositories (F4-01).

    Two modes:

    - **Bound** (``Repo(session)``): every method works inside the given
      session, i.e. the request's unit of work opened by
      ``app.db.get_request_session``. Nothing is committed here: the request
      commits once at the end, or rolls everything back on any exception.
      Each method flushes before returning, so constraint violations still
      surface inside the method that caused them.
    - **Standalone** (``Repo()``): each method opens and commits its own
      session, as before F4-01. For code that runs outside a request or after
      it (background tasks, the BGG import job, scripts, tests).
    """

    def __init__(self, session: AsyncSession | None = None) -> None:
        self._session = session

    @asynccontextmanager
    async def _db(self) -> AsyncIterator[AsyncSession]:
        if self._session is None:
            async with get_db_session() as session:
                yield session
        else:
            yield self._session
            await self._session.flush()
