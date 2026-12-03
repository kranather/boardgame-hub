import uuid

from sqlalchemy import delete, func, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.orm_models.import_job import ImportJobTable
from app.repositories.abstractions.import_job_repository import ImportJobRepository
from app.repositories.models.import_job_repo import ImportJobDb, ImportJobProgress
from app.repositories.postgresqldb.base import PostgresRepository

RUNNING = "running"
_FRESH = {
    "status": RUNNING, "total": 0, "processed": 0, "imported": 0, "skipped": 0,
    "errors": 0, "games": [], "error_message": None,
}


class PostgresImportJobRepository(PostgresRepository, ImportJobRepository):

    async def get(self, user_id: uuid.UUID) -> ImportJobDb | None:
        async with self._db() as session:
            row = await session.get(ImportJobTable, user_id, populate_existing=True)
            return ImportJobDb.model_validate(row) if row else None

    async def start(self, user_id: uuid.UUID) -> ImportJobDb | None:
        # one statement: insert, or replace a finished job, never a running one
        stmt = (
            pg_insert(ImportJobTable)
            .values(user_id=user_id, **_FRESH)
            .on_conflict_do_update(
                index_elements=[ImportJobTable.user_id],
                set_={**_FRESH, "started_at": func.now(), "updated_at": func.now()},
                where=ImportJobTable.status != RUNNING,
            )
            .returning(ImportJobTable)
        )
        async with self._db() as session:
            row = (await session.execute(stmt)).scalar_one_or_none()
            return ImportJobDb.model_validate(row) if row else None

    async def update(self, user_id: uuid.UUID, progress: ImportJobProgress) -> None:
        values = progress.model_dump(exclude_unset=True)
        async with self._db() as session:
            await session.execute(
                update(ImportJobTable)
                .where(ImportJobTable.user_id == user_id)
                .values(**values, updated_at=func.now())
            )

    async def remove_finished(self, user_id: uuid.UUID) -> ImportJobDb | None:
        async with self._db() as session:
            row = (await session.execute(
                delete(ImportJobTable)
                .where(ImportJobTable.user_id == user_id, ImportJobTable.status != RUNNING)
                .returning(ImportJobTable)
            )).scalar_one_or_none()
            return ImportJobDb.model_validate(row) if row else None

    async def interrupt_running(self, message: str) -> int:
        async with self._db() as session:
            result = await session.execute(
                update(ImportJobTable)
                .where(ImportJobTable.status == RUNNING)
                .values(status="error", error_message=message, updated_at=func.now())
            )
            return result.rowcount or 0
