import uuid
from datetime import datetime
from typing import List

from sqlalchemy import delete as sa_delete, select

from app.repositories.postgresqldb.base import PostgresRepository
from app.helpers.helper_service import now_iso, now_iso_str
from app.orm_models.game_session import GameSessionTable
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.models.game_session_repo import (
    DateOptionDb,
    GameOptionDb,
    GameSessionCreateDb,
    GameSessionDb,
    GameSessionFilter,
    GameSessionParticipantState,
    GameSessionState,
    GameSessionUpdateDb,
)


def _orm_to_pydantic(row: GameSessionTable) -> GameSessionDb:
    """Convert a SQLAlchemy ORM row to the Pydantic GameSessionDb model."""
    return GameSessionDb.model_validate(row, from_attributes=True)


async def _get_or_404(
    session, gamesession_id: uuid.UUID, for_update: bool = False
) -> GameSessionTable:
    """Fetch a session row by id, raising ValueError if not found.

    With `for_update=True` the row is locked (SELECT ... FOR UPDATE) until the
    surrounding transaction ends: every method that changes a session takes
    the lock (F4-02), so two requests on the same session run one after the
    other and neither loses the other's change. ``populate_existing`` reloads the row even
    if this session already holds it (request unit of work, F4-01): otherwise
    the lock would be taken on fresh data but the changes applied to the
    stale copy read earlier in the request."""
    row = await session.get(
        GameSessionTable,
        gamesession_id,
        with_for_update=for_update,
        populate_existing=for_update,
    )
    if not row:
        raise ValueError(f"GameSession {gamesession_id} not found.")
    return row


class PostgresGameSessionsRepository(PostgresRepository, GameSessionsRepository):

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, gamesession_id: uuid.UUID) -> GameSessionDb | None:
        async with self._db() as session:
            row = await session.get(GameSessionTable, gamesession_id)
        return _orm_to_pydantic(row) if row else None

    async def find_created_by(self, user_id: uuid.UUID, limit: int) -> List[GameSessionDb]:
        async with self._db() as session:
            result = await session.execute(
                select(GameSessionTable)
                .where(GameSessionTable.created_by == user_id)
                .order_by(GameSessionTable.created_at.desc(), GameSessionTable.id)
                .limit(limit)
            )
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    async def get_all(self, limit: int = 1000) -> List[GameSessionDb]:
        async with self._db() as session:
            result = await session.execute(
                select(GameSessionTable)
                .order_by(GameSessionTable.created_at.desc())
                .limit(limit)
            )
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    async def find_all(self, filters: GameSessionFilter, limit: int = 500) -> List[GameSessionDb]:
        # participants is a JSONB array of objects — use the @> operator to check
        # if any element contains {"user_id": "<id>"} (containment query)
        user_id_str = str(filters.user_id)

        query = (
            select(GameSessionTable)
            .where(
                GameSessionTable.participants.contains(
                    [{"user_id": user_id_str}]
                )
            )
        )

        if filters.group_id:
            query = query.where(GameSessionTable.play_group_id == filters.group_id)

        if filters.status:
            query = query.where(GameSessionTable.status == filters.status)
        elif not filters.include_closed:
            query = query.where(
                GameSessionTable.status.not_in(
                    [GameSessionState.CLOSED, GameSessionState.CANCELLED]
                )
            )

        # newest first, so that `limit` keeps the most recent sessions and the
        # answer does not depend on the order PostgreSQL happens to read (F4-13)
        query = query.order_by(GameSessionTable.created_at.desc(), GameSessionTable.id).limit(limit)

        async with self._db() as session:
            result = await session.execute(query)
            rows = result.scalars().all()

        return [_orm_to_pydantic(row) for row in rows]

    async def find_expired_voting_sessions(self, limit: int = 500) -> List[GameSessionDb]:
        """Return sessions still in VOTING whose deadline has passed. Used by
        the deadline scheduler to drive closure without waiting for a read."""
        query = (
            select(GameSessionTable)
            .where(GameSessionTable.status == GameSessionState.VOTING)
            .where(GameSessionTable.deadline.is_not(None))
            .where(GameSessionTable.deadline <= now_iso())
            .order_by(GameSessionTable.deadline.asc())
            .limit(limit)
        )
        async with self._db() as session:
            result = await session.execute(query)
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def delete_by_group(self, group_id: uuid.UUID) -> None:
        async with self._db() as session:
            await session.execute(
                sa_delete(GameSessionTable).where(GameSessionTable.play_group_id == group_id)
            )

    async def create(self, gamesession: GameSessionCreateDb) -> None:
        async with self._db() as session:
            row = GameSessionTable(
                id=gamesession.id,
                play_group_id=gamesession.play_group_id,
                created_by=gamesession.created_by,
                created_at=gamesession.created_at,
                status=gamesession.status,
                deadline=gamesession.deadline,
                date_selection_type=gamesession.date_selection_type,
                game_selection_type=gamesession.game_selection_type,
                fixed_date=gamesession.fixed_date,
                fixed_boardgame_id=gamesession.fixed_boardgame_id,
                fixed_expansion_ids=[str(eid) for eid in gamesession.fixed_expansion_ids],
                final_date=gamesession.final_date,
                final_boardgame_id=gamesession.final_boardgame_id,
                participants=[p.model_dump(mode="json") for p in gamesession.participants],
                summary=gamesession.summary,
            )

            # Set JSONB nullable fields only when they have a value.
            # Passing None to the constructor would store JSON "null"
            # instead of SQL NULL (SQLAlchemy JSONB bind processor quirk).
            if gamesession.date_options is not None:
                row.date_options = [d.model_dump(mode="json") for d in gamesession.date_options]
            if gamesession.date_poll is not None:
                row.date_poll = gamesession.date_poll.model_dump(mode="json")
            if gamesession.game_poll is not None:
                row.game_poll = gamesession.game_poll.model_dump(mode="json")

            session.add(row)

    async def update(self, gamesession_id: uuid.UUID, update_data: GameSessionUpdateDb) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            data = update_data.model_dump(mode="json", exclude_unset=True)
            for field, value in data.items():
                setattr(row, field, value)

    async def cancel_session(self, gamesession_id: uuid.UUID) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            row.status = GameSessionState.CANCELLED

    async def move_to_tie_break(self, gamesession_id: uuid.UUID) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            row.status = GameSessionState.TIE_BREAK

    async def auto_decline_pending(self, gamesession_id: uuid.UUID) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            changed = False
            for participant in row.participants:
                if participant["status"] == GameSessionParticipantState.PENDING.value:
                    participant["status"] = GameSessionParticipantState.DECLINED.value
                    participant["responded_at"] = now_iso_str()
                    changed = True
            if changed:
                flag_modified(row, "participants")

    async def withdraw_participant(self, gamesession_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            user_id_str = str(user_id)

            participant = next(
                (p for p in row.participants if p["user_id"] == user_id_str), None
            )
            if participant is None:
                return False
            participant["status"] = GameSessionParticipantState.DECLINED.value
            participant["responded_at"] = now_iso_str()
            flag_modified(row, "participants")

            for column in ("date_poll", "game_poll"):
                poll = getattr(row, column)
                if poll and any(v["user_id"] == user_id_str for v in poll["votes"]):
                    poll["votes"] = [v for v in poll["votes"] if v["user_id"] != user_id_str]
                    flag_modified(row, column)
            return True

    async def close_session(
        self,
        gamesession_id: uuid.UUID,
        final_date: datetime,
        final_boardgame_id: uuid.UUID,
        summary: str | None = None,
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            row.status = GameSessionState.CLOSED
            row.final_date = final_date
            row.final_boardgame_id = final_boardgame_id
            if summary is not None:
                row.summary = summary

    # ------------------------------------------------------------------
    # Nested JSONB mutations
    # For these three methods MongoDB offered atomic array operators
    # ($set with .$, $push, $pull). In PostgreSQL we use the pattern:
    #   fetch row → mutate the Python list/dict → SQLAlchemy detects the
    #   change on commit via flag_modified.
    # ------------------------------------------------------------------

    async def update_session_status_response(
        self,
        session_id: uuid.UUID,
        user_id: uuid.UUID,
        response: GameSessionParticipantState,
    ) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)

            # Mutate the participant entry inside the JSONB list
            user_id_str = str(user_id)
            updated = False
            for participant in row.participants:
                if participant["user_id"] == user_id_str:
                    participant["status"] = response.value
                    participant["responded_at"] = now_iso_str()
                    updated = True
                    break

            if not updated:
                raise ValueError(f"User {user_id} is not a participant of session {session_id}.")

            # SQLAlchemy cannot automatically detect in-place mutations of JSONB
            # lists/dicts — flag_modified tells it to include this column in the UPDATE
            flag_modified(row, "participants")

    async def replace_session_date_votes(
        self,
        gamesession_id: uuid.UUID,
        user_id: uuid.UUID,
        option_ids: List[uuid.UUID],
    ) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            # Row lock: concurrent votes on the same session are serialised,
            # so no vote is lost by the JSONB read-modify-write.
            row = await _get_or_404(session, gamesession_id, for_update=True)

            if not row.date_poll:
                raise ValueError(f"GameSession {gamesession_id} has no active date poll.")

            user_id_str = str(user_id)
            voted_at = now_iso_str()
            row.date_poll["votes"] = [
                v for v in row.date_poll["votes"] if v["user_id"] != user_id_str
            ] + [
                {"user_id": user_id_str, "option_id": str(option_id), "voted_at": voted_at}
                for option_id in option_ids
            ]

            flag_modified(row, "date_poll")

    async def replace_session_game_votes(
        self,
        gamesession_id: uuid.UUID,
        user_id: uuid.UUID,
        votes: List[tuple[uuid.UUID, List[uuid.UUID]]],
    ) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)

            if not row.game_poll:
                raise ValueError(f"GameSession {gamesession_id} has no active game poll.")

            user_id_str = str(user_id)
            voted_at = now_iso_str()
            row.game_poll["votes"] = [
                v for v in row.game_poll["votes"] if v["user_id"] != user_id_str
            ] + [
                {
                    "user_id": user_id_str,
                    "option_id": str(option_id),
                    "expansion_ids": [str(eid) for eid in expansion_ids],
                    "voted_at": voted_at,
                }
                for option_id, expansion_ids in votes
            ]

            flag_modified(row, "game_poll")

    async def add_date_poll_option(
        self, session_id: uuid.UUID, option: DateOptionDb
    ) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            if not row.date_poll:
                raise ValueError(f"GameSession {session_id} has no date poll.")
            row.date_poll["options"].append(option.model_dump(mode="json"))
            flag_modified(row, "date_poll")

    async def remove_date_poll_option(
        self, session_id: uuid.UUID, option_id: uuid.UUID
    ) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            if not row.date_poll:
                raise ValueError(f"GameSession {session_id} has no date poll.")
            option_id_str = str(option_id)
            votes_for_option = [v for v in row.date_poll["votes"] if v["option_id"] == option_id_str]
            if votes_for_option:
                raise ValueError("Cannot remove an option that already has votes.")
            row.date_poll["options"] = [
                o for o in row.date_poll["options"] if o["id"] != option_id_str
            ]
            flag_modified(row, "date_poll")

    async def add_game_poll_option(
        self, session_id: uuid.UUID, option: GameOptionDb
    ) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            if not row.game_poll:
                raise ValueError(f"GameSession {session_id} has no game poll.")
            row.game_poll["options"].append(option.model_dump(mode="json"))
            flag_modified(row, "game_poll")

    async def remove_game_poll_option(
        self, session_id: uuid.UUID, option_id: uuid.UUID
    ) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            if not row.game_poll:
                raise ValueError(f"GameSession {session_id} has no game poll.")
            option_id_str = str(option_id)
            votes_for_option = [v for v in row.game_poll["votes"] if v["option_id"] == option_id_str]
            if votes_for_option:
                raise ValueError("Cannot remove an option that already has votes.")
            row.game_poll["options"] = [
                o for o in row.game_poll["options"] if o["id"] != option_id_str
            ]
            flag_modified(row, "game_poll")

    async def erase_user(
        self, gamesession_id: uuid.UUID, user_id: uuid.UUID, new_creator_id: uuid.UUID
    ) -> None:
        from sqlalchemy.orm.attributes import flag_modified

        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            user_id_str = str(user_id)

            row.participants = [p for p in row.participants if p["user_id"] != user_id_str]
            flag_modified(row, "participants")
            for column in ("date_poll", "game_poll"):
                poll = getattr(row, column)
                if poll and any(v["user_id"] == user_id_str for v in poll["votes"]):
                    poll["votes"] = [v for v in poll["votes"] if v["user_id"] != user_id_str]
                    flag_modified(row, column)
            if row.created_by == user_id:
                row.created_by = new_creator_id
