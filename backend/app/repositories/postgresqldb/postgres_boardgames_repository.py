import uuid
from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session
from app.orm_models.boardgame import BoardGameTable
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.models.boardgame_repo import (
    BoardGameDb,
    BoardGameFilter,
    NewBoardGameDb,
    UpdateBoardGameDb,
)


def _orm_to_pydantic(row: BoardGameTable) -> BoardGameDb:
    """Convert a SQLAlchemy ORM row to the Pydantic model used by the rest of the app."""
    return BoardGameDb.model_validate(row, from_attributes=True)


class PostgresBoardGameRepository(BoardgamesRepository):

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, boardgame_id: uuid.UUID) -> BoardGameDb | None:
        async with get_db_session() as session:
            row = await session.get(BoardGameTable, boardgame_id)
        return _orm_to_pydantic(row) if row else None

    async def get_by_bgg_id(self, bgg_id: str) -> BoardGameDb | None:
        async with get_db_session() as session:
            result = await session.execute(
                select(BoardGameTable).where(BoardGameTable.bgg_id == bgg_id)
            )
            row = result.scalar_one_or_none()
        return _orm_to_pydantic(row) if row else None

    async def get_all(self, limit: int = 1000) -> List[BoardGameDb]:
        async with get_db_session() as session:
            result = await session.execute(
                select(BoardGameTable).limit(limit)
            )
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def create(self, boardgame: NewBoardGameDb) -> None:
        async with get_db_session() as session:
            row = BoardGameTable(
                id=boardgame.id,
                canonical_name=boardgame.canonical_name,
                min_players=boardgame.min_players,
                max_players=boardgame.max_players,
                best_player_count=boardgame.best_player_count or [],
                genres=boardgame.genres or [],
                categories=boardgame.categories or [],
                weight=boardgame.weight,
                playing_time=boardgame.playing_time,
                year_released=boardgame.year_released,
                image_url=boardgame.image_url,
                description=boardgame.description,
                metadata_sources=[s.model_dump(mode="json") for s in boardgame.metadata_sources],
                bgg_id=boardgame.bgg_id,
                created_at=boardgame.created_at,
            )
            session.add(row)

    async def update(self, boardgame_id: uuid.UUID, update_data: UpdateBoardGameDb) -> None:
        async with get_db_session() as session:
            row = await session.get(BoardGameTable, boardgame_id)
            if not row:
                return

            row.min_players       = update_data.min_players
            row.max_players       = update_data.max_players
            row.best_player_count = update_data.best_player_count or []
            row.genres            = update_data.genres or []
            row.categories        = update_data.categories or []
            row.weight            = update_data.weight
            row.playing_time      = update_data.playing_time
            row.year_released     = update_data.year_released
            row.image_url         = update_data.image_url
            row.description       = update_data.description
            row.metadata_sources  = [s.model_dump(mode="json") for s in update_data.metadata_sources]
            row.bgg_id            = update_data.bgg_id

    # ------------------------------------------------------------------
    # Filter / search
    # ------------------------------------------------------------------

    async def find_all(self, filter: BoardGameFilter, limit: int = 500) -> List[BoardGameDb]:
        query = select(BoardGameTable)

        if filter.game_ids:
            query = query.where(BoardGameTable.id.in_(filter.game_ids))
        if filter.canonical_name:
            query = query.where(BoardGameTable.canonical_name.ilike(f"%{filter.canonical_name}%"))
        if filter.min_players is not None:
            query = query.where(BoardGameTable.min_players <= filter.min_players)
        if filter.max_players is not None:
            query = query.where(BoardGameTable.max_players >= filter.max_players)
        if filter.min_weight is not None:
            query = query.where(BoardGameTable.weight >= filter.min_weight)
        if filter.max_weight is not None:
            query = query.where(BoardGameTable.weight <= filter.max_weight)
        if filter.min_time is not None:
            query = query.where(BoardGameTable.playing_time >= filter.min_time)
        if filter.max_time is not None:
            query = query.where(BoardGameTable.playing_time <= filter.max_time)
        if filter.genres:
            # PostgreSQL ARRAY overlap operator: genres && ARRAY[...]
            query = query.where(BoardGameTable.genres.overlap(filter.genres))

        query = query.limit(limit)

        async with get_db_session() as session:
            result = await session.execute(query)
            rows = result.scalars().all()

        return [_orm_to_pydantic(row) for row in rows]