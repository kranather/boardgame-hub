import uuid
from typing import List

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.helpers.helper_game_service import normalize_game_name
from app.repositories.postgresqldb.base import PostgresRepository
from app.orm_models.boardgame import BoardGameTable
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.models.boardgame_repo import (
    BoardGameNameEntry,
    BoardGameDb,
    BoardGameFilter,
    NewBoardGameDb,
    RecommendType,
    UpdateBoardGameDb,
)


def _serialize_player_count(player_count: dict | None) -> dict | None:
    """Convert {int: RecommendType} to {str: str} for JSONB storage."""
    if not player_count:
        return None

    result = {}
    for player_n, recommend_type in player_count.items():
        result[str(player_n)] = recommend_type.value
    return result


def _orm_to_pydantic(row: BoardGameTable) -> BoardGameDb:
    """Convert a SQLAlchemy ORM row to the Pydantic model used by the rest of the app."""
    return BoardGameDb.model_validate(row, from_attributes=True)


def _escape_like(text: str) -> str:
    """Escape the characters LIKE treats as wildcards, and the escape itself."""
    backslash = chr(92)
    return (
        text.replace(backslash, backslash * 2)
        .replace("%", backslash + "%")
        .replace("_", backslash + "_")
    )


class PostgresBoardGameRepository(PostgresRepository, BoardgamesRepository):

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, boardgame_id: uuid.UUID) -> BoardGameDb | None:
        async with self._db() as session:
            row = await session.get(BoardGameTable, boardgame_id)
        return _orm_to_pydantic(row) if row else None

    async def get_by_bgg_id(self, bgg_id: str) -> BoardGameDb | None:
        async with self._db() as session:
            result = await session.execute(
                select(BoardGameTable).where(BoardGameTable.bgg_id == bgg_id)
            )
            row = result.scalar_one_or_none()
        return _orm_to_pydantic(row) if row else None

    async def get_all(self, limit: int = 1000) -> List[BoardGameDb]:
        async with self._db() as session:
            result = await session.execute(
                select(BoardGameTable).limit(limit)
            )
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    async def find_by_normalized_name(self, normalized_name: str) -> List[BoardGameNameEntry]:
        async with self._db() as session:
            result = await session.execute(
                select(
                    BoardGameTable.id,
                    BoardGameTable.canonical_name,
                    BoardGameTable.bgg_id,
                    BoardGameTable.year_released,
                ).where(BoardGameTable.normalized_name == normalized_name)
            )
            rows = result.all()
        return [BoardGameNameEntry.model_validate(row._asdict()) for row in rows]

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def create(self, boardgame: NewBoardGameDb) -> uuid.UUID:
        # INSERT ... ON CONFLICT (bgg_id) WHERE bgg_id IS NOT NULL DO NOTHING prevents
        # duplicate rows when two users concurrently import the same BGG game
        # (check-then-insert race condition).
        # The WHERE predicate is required: the unique index boardgames_bgg_id_unique
        # is *partial* (migration 20260413), and Postgres only infers a partial index
        # as the conflict arbiter when the ON CONFLICT clause repeats its predicate.
        # Rows with bgg_id = NULL (manual games) never conflict and are always inserted.
        async with self._db() as session:
            stmt = pg_insert(BoardGameTable).values(
                id=boardgame.id,
                canonical_name=boardgame.canonical_name,
                normalized_name=normalize_game_name(boardgame.canonical_name),
                min_players=boardgame.min_players,
                max_players=boardgame.max_players,
                player_count=_serialize_player_count(boardgame.player_count),
                genres=boardgame.genres or [],
                categories=boardgame.categories or [],
                weight=boardgame.weight,
                average_rating=boardgame.average_rating,
                playing_time=boardgame.playing_time,
                year_released=boardgame.year_released,
                image_url=boardgame.image_url,
                thumbnail_url=boardgame.thumbnail_url,
                description=boardgame.description,
                metadata_sources=[s.model_dump(mode="json") for s in boardgame.metadata_sources],
                bgg_id=boardgame.bgg_id,
                subtype=boardgame.subtype,
                parent_bgg_id=boardgame.parent_bgg_id,
                created_at=boardgame.created_at,
            ).on_conflict_do_nothing(
                index_elements=[BoardGameTable.bgg_id],
                index_where=BoardGameTable.bgg_id.isnot(None),
            ).returning(BoardGameTable.id)
            inserted_id = (await session.execute(stmt)).scalar_one_or_none()
            if inserted_id is not None:
                return inserted_id

            # Conflict: another row already owns this bgg_id — return its id.
            existing_id = (
                await session.execute(
                    select(BoardGameTable.id).where(BoardGameTable.bgg_id == boardgame.bgg_id)
                )
            ).scalar_one()
            return existing_id

    async def update(self, boardgame_id: uuid.UUID, update_data: UpdateBoardGameDb) -> None:
        async with self._db() as session:
            row = await session.get(BoardGameTable, boardgame_id)
            if not row:
                return

            explicitly_set = update_data.model_fields_set

            if 'min_players'   in explicitly_set: row.min_players   = update_data.min_players
            if 'max_players'   in explicitly_set: row.max_players   = update_data.max_players
            if 'player_count'  in explicitly_set: row.player_count  = _serialize_player_count(update_data.player_count)
            if 'genres'        in explicitly_set: row.genres        = update_data.genres or []
            if 'categories'    in explicitly_set: row.categories    = update_data.categories or []
            if 'weight'          in explicitly_set: row.weight          = update_data.weight
            if 'average_rating'  in explicitly_set: row.average_rating  = update_data.average_rating
            if 'playing_time'    in explicitly_set: row.playing_time    = update_data.playing_time
            if 'year_released' in explicitly_set: row.year_released = update_data.year_released
            if 'image_url'     in explicitly_set: row.image_url     = update_data.image_url
            if 'thumbnail_url' in explicitly_set: row.thumbnail_url = update_data.thumbnail_url
            if 'description'   in explicitly_set: row.description   = update_data.description
            if 'metadata_sources' in explicitly_set: row.metadata_sources = [s.model_dump(mode="json") for s in update_data.metadata_sources]
            if 'bgg_id'           in explicitly_set: row.bgg_id           = update_data.bgg_id
            if 'subtype'          in explicitly_set: row.subtype          = update_data.subtype
            if 'parent_bgg_id'   in explicitly_set: row.parent_bgg_id   = update_data.parent_bgg_id

    # ------------------------------------------------------------------
    # Filter / search
    # ------------------------------------------------------------------

    async def find_all(self, filter: BoardGameFilter, limit: int = 500) -> List[BoardGameDb]:
        query = select(BoardGameTable)

        if filter.game_ids:
            query = query.where(BoardGameTable.id.in_(filter.game_ids))
        if filter.canonical_name:
            # "%" and "_" typed by the user are letters, not wildcards (F4-13)
            pattern = f"%{_escape_like(filter.canonical_name)}%"
            query = query.where(BoardGameTable.canonical_name.ilike(pattern, escape="\\"))
        if filter.players is not None:
            query = query.where(
                BoardGameTable.min_players <= filter.players,
                BoardGameTable.max_players >= filter.players,
            )
            if filter.best_only:
                # player_count is JSONB {"2": "Best", ...}; NULL never matches
                query = query.where(
                    BoardGameTable.player_count[str(filter.players)].astext
                    == RecommendType.BEST.value
                )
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

        async with self._db() as session:
            result = await session.execute(query)
            rows = result.scalars().all()

        return [_orm_to_pydantic(row) for row in rows]