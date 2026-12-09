import uuid
from typing import List

from sqlalchemy import delete as sa_delete, select
from sqlalchemy.orm.attributes import flag_modified

from app.repositories.postgresqldb.base import PostgresRepository
from app.helpers.helper_service import now_iso_str
from app.orm_models.user_library import UserLibraryTable
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.repositories.models.user_libraries_repo import UserLibraryDb


def _orm_to_pydantic(row: UserLibraryTable) -> UserLibraryDb:
    """Convert a SQLAlchemy ORM row to the Pydantic UserLibraryDb model."""
    return UserLibraryDb.model_validate(row, from_attributes=True)


class PostgresUserLibrariesRepository(PostgresRepository, UserLibrariesRepository):

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_user_id(self, user_id: uuid.UUID) -> UserLibraryDb | None:
        async with self._db() as session:
            row = await session.get(UserLibraryTable, user_id)
        return _orm_to_pydantic(row) if row else None

    async def get_by_user_ids(
        self, user_ids: list[uuid.UUID], limit: int = 100
    ) -> List[UserLibraryDb]:
        async with self._db() as session:
            result = await session.execute(
                select(UserLibraryTable)
                .where(UserLibraryTable.user_id.in_(user_ids))
                .limit(limit)
            )
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def create(self, user_library: UserLibraryDb) -> None:
        async with self._db() as session:
            row = UserLibraryTable(
                user_id=user_library.user_id,
                games=[g.model_dump(mode="json") for g in user_library.games],
            )
            session.add(row)

    # ------------------------------------------------------------------
    # Nested JSONB mutations
    # ------------------------------------------------------------------

    async def add_boardgame(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
    ) -> bool:
        """Add a boardgame to the user's library. Returns True if added, False if already present.

        The duplicate check and the append happen inside the same database transaction,
        preventing a check-then-act race condition when two concurrent imports try to add
        the same game to the same user's library.
        """
        async with self._db() as session:
            row = await session.get(
                UserLibraryTable, user_id, with_for_update=True, populate_existing=True
            )

            if not row:
                # Mirror Mongo's upsert=True — create the library on the fly
                # if it does not exist yet
                row = UserLibraryTable(user_id=user_id, games=[])
                session.add(row)

            boardgame_id_str = str(boardgame_id)
            if any(g["boardgame_id"] == boardgame_id_str for g in row.games):
                return False

            row.games.append({
                "boardgame_id": boardgame_id_str,
                "is_visible": is_visible,
                "added_at": now_iso_str(),
            })
            flag_modified(row, "games")
            return True

    async def remove_boardgame(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID
    ) -> None:
        async with self._db() as session:
            row = await session.get(
                UserLibraryTable, user_id, with_for_update=True, populate_existing=True
            )
            if not row:
                return

            boardgame_id_str = str(boardgame_id)
            row.games = [g for g in row.games if g["boardgame_id"] != boardgame_id_str]
            flag_modified(row, "games")

    async def clear(self, user_id: uuid.UUID) -> int:
        async with self._db() as session:
            row = await session.get(
                UserLibraryTable, user_id, with_for_update=True, populate_existing=True
            )
            if not row or not row.games:
                return 0

            removed = len(row.games)
            row.games = []
            flag_modified(row, "games")
            return removed

    async def set_visibility(
        self, user_id: uuid.UUID, boardgame_id: uuid.UUID, is_visible: bool = True
    ) -> bool:
        async with self._db() as session:
            row = await session.get(
                UserLibraryTable, user_id, with_for_update=True, populate_existing=True
            )
            if not row:
                return False

            boardgame_id_str = str(boardgame_id)
            for game in row.games:
                if game["boardgame_id"] == boardgame_id_str:
                    game["is_visible"] = is_visible
                    flag_modified(row, "games")
                    return True

            return False

    async def delete(self, user_id: uuid.UUID) -> None:
        async with self._db() as session:
            await session.execute(
                sa_delete(UserLibraryTable).where(UserLibraryTable.user_id == user_id)
            )
