import uuid
from datetime import datetime
from typing import List

from sqlalchemy import delete as sa_delete, exists, select

from app.repositories.postgresqldb.base import PostgresRepository
from app.helpers.helper_service import now_iso
from app.orm_models.game_session import (
    DATE_POLL,
    GAME_POLL,
    GameSessionTable,
    PollOptionTable,
    PollVoteTable,
    SessionParticipantTable,
    SessionPollTable,
)
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.models.game_session_repo import (
    DateOptionDb,
    DatePollDb,
    GameOptionDb,
    GamePollDb,
    GameSessionCreateDb,
    GameSessionDb,
    GameSessionFilter,
    GameSessionParticipantState,
    GameSessionState,
    GameSessionUpdateDb,
)


def _participant_row(position: int, participant) -> SessionParticipantTable:
    return SessionParticipantTable(
        user_id=participant.user_id,
        position=position,
        status=participant.status.value,
        responded_at=participant.responded_at,
    )


def _option_row(position: int, option: DateOptionDb | GameOptionDb) -> PollOptionTable:
    if isinstance(option, DateOptionDb):
        return PollOptionTable(id=option.id, position=position, date=option.date, time=option.time)
    return PollOptionTable(
        id=option.id,
        position=position,
        boardgame_id=option.boardgame_id,
        expansion_ids=list(option.expansion_ids),
    )


def _poll_row(poll_type: str, poll: DatePollDb | GamePollDb) -> SessionPollTable:
    given: list[DateOptionDb | GameOptionDb] = list(poll.options)
    options = [_option_row(position, o) for position, o in enumerate(given)]
    by_id = {o.id: o for o in options}
    for vote in poll.votes:
        option = by_id.get(vote.option_id)
        if option is not None:
            option.votes.append(PollVoteTable(
                user_id=vote.user_id,
                expansion_ids=list(vote.expansion_ids),
                voted_at=vote.voted_at,
            ))
    return SessionPollTable(id=poll.id, poll_type=poll_type, options=options)


def _replace_votes(
    poll: SessionPollTable,
    user_id: uuid.UUID,
    votes: List[tuple[uuid.UUID, List[uuid.UUID]]],
) -> None:
    """The user's votes in the poll become exactly `votes` (option, expansions).
    A vote kept is updated in place: deleting it and adding it again in the
    same flush would hit the primary key (option, user)."""
    wanted = dict(votes)
    voted_at = now_iso()
    for option in poll.options:
        mine = next((v for v in option.votes if v.user_id == user_id), None)
        if option.id in wanted:
            if mine is None:
                option.votes.append(PollVoteTable(user_id=user_id, voted_at=voted_at))
                mine = option.votes[-1]
            mine.expansion_ids = list(wanted.pop(option.id))
            mine.voted_at = voted_at
        elif mine is not None:
            option.votes.remove(mine)
    if wanted:
        raise ValueError(f"Options {sorted(map(str, wanted))} are not in the poll.")


def _drop_votes_of(row: GameSessionTable, user_id: uuid.UUID) -> None:
    for poll in row.polls:
        for option in poll.options:
            for vote in [v for v in option.votes if v.user_id == user_id]:
                option.votes.remove(vote)


def _add_option(poll: SessionPollTable, option: DateOptionDb | GameOptionDb) -> None:
    position = max((o.position for o in poll.options), default=-1) + 1
    poll.options.append(_option_row(position, option))


def _remove_option(poll: SessionPollTable, option_id: uuid.UUID) -> None:
    option = next((o for o in poll.options if o.id == option_id), None)
    if option is None:
        return
    if option.votes:
        raise ValueError("Cannot remove an option that already has votes.")
    poll.options.remove(option)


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
        # the sessions the user takes part in (any status)
        query = select(GameSessionTable).where(
            exists().where(
                SessionParticipantTable.gamesession_id == GameSessionTable.id,
                SessionParticipantTable.user_id == filters.user_id,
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
                participants=[
                    _participant_row(position, p)
                    for position, p in enumerate(gamesession.participants)
                ],
                summary=gamesession.summary,
            )
            if gamesession.date_poll is not None:
                row.polls.append(_poll_row(DATE_POLL, gamesession.date_poll))
            if gamesession.game_poll is not None:
                row.polls.append(_poll_row(GAME_POLL, gamesession.game_poll))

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
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            for participant in row.participants:
                if participant.status == GameSessionParticipantState.PENDING.value:
                    participant.status = GameSessionParticipantState.DECLINED.value
                    participant.responded_at = now_iso()

    async def withdraw_participant(self, gamesession_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)

            participant = next((p for p in row.participants if p.user_id == user_id), None)
            if participant is None:
                return False
            participant.status = GameSessionParticipantState.DECLINED.value
            participant.responded_at = now_iso()
            _drop_votes_of(row, user_id)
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
    # Participants
    # ------------------------------------------------------------------

    async def update_session_status_response(
        self,
        session_id: uuid.UUID,
        user_id: uuid.UUID,
        response: GameSessionParticipantState,
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            participant = next((p for p in row.participants if p.user_id == user_id), None)
            if participant is None:
                raise ValueError(f"User {user_id} is not a participant of session {session_id}.")
            participant.status = response.value
            participant.responded_at = now_iso()

    # ------------------------------------------------------------------
    # Polls: options and votes are rows (F6-01c), changed through the ORM
    # with the session row locked, as every change of a session (F4-02)
    # ------------------------------------------------------------------

    async def replace_session_date_votes(
        self,
        gamesession_id: uuid.UUID,
        user_id: uuid.UUID,
        option_ids: List[uuid.UUID],
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            if row.date_poll is None:
                raise ValueError(f"GameSession {gamesession_id} has no active date poll.")
            _replace_votes(row.date_poll, user_id, [(option_id, []) for option_id in option_ids])

    async def replace_session_game_votes(
        self,
        gamesession_id: uuid.UUID,
        user_id: uuid.UUID,
        votes: List[tuple[uuid.UUID, List[uuid.UUID]]],
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            if row.game_poll is None:
                raise ValueError(f"GameSession {gamesession_id} has no active game poll.")
            _replace_votes(row.game_poll, user_id, votes)

    async def add_date_poll_option(
        self, session_id: uuid.UUID, option: DateOptionDb
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            if row.date_poll is None:
                raise ValueError(f"GameSession {session_id} has no date poll.")
            _add_option(row.date_poll, option)

    async def remove_date_poll_option(
        self, session_id: uuid.UUID, option_id: uuid.UUID
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            if row.date_poll is None:
                raise ValueError(f"GameSession {session_id} has no date poll.")
            _remove_option(row.date_poll, option_id)

    async def add_game_poll_option(
        self, session_id: uuid.UUID, option: GameOptionDb
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            if row.game_poll is None:
                raise ValueError(f"GameSession {session_id} has no game poll.")
            _add_option(row.game_poll, option)

    async def remove_game_poll_option(
        self, session_id: uuid.UUID, option_id: uuid.UUID
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, session_id, for_update=True)
            if row.game_poll is None:
                raise ValueError(f"GameSession {session_id} has no game poll.")
            _remove_option(row.game_poll, option_id)

    async def erase_user(
        self, gamesession_id: uuid.UUID, user_id: uuid.UUID, new_creator_id: uuid.UUID
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, gamesession_id, for_update=True)
            for participant in [p for p in row.participants if p.user_id == user_id]:
                row.participants.remove(participant)
            _drop_votes_of(row, user_id)
            if row.created_by == user_id:
                row.created_by = new_creator_id
