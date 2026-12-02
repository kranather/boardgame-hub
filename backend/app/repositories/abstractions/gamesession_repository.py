from abc import ABC, abstractmethod
from datetime import datetime
from typing import List
import uuid

from app.repositories.models.game_session_repo import DateOptionDb, GameOptionDb, GameSessionCreateDb, GameSessionDb, GameSessionFilter, GameSessionParticipantState, GameSessionUpdateDb


class GameSessionsRepository(ABC):

    @abstractmethod
    async def get_by_id(self, gamesession_id: uuid.UUID) -> GameSessionDb | None:
        pass

    @abstractmethod
    async def get_all(self, limit: int) -> List[GameSessionDb] | None:
        pass

    @abstractmethod
    async def update(self, gamesession_id: uuid.UUID, update_data: GameSessionUpdateDb):
        pass

    @abstractmethod
    async def create(self, gamesession: GameSessionCreateDb) -> None:
        pass

    @abstractmethod
    async def update_session_status_response(
        self,
        session_id: uuid.UUID,
        user_id: uuid.UUID,
        response: GameSessionParticipantState
    ) -> None:
        pass

    @abstractmethod
    async def find_all(
        self, filters: GameSessionFilter, limit: int
    ) -> List[GameSessionDb]:
        pass

    @abstractmethod
    async def find_expired_voting_sessions(self, limit: int = 500) -> List[GameSessionDb]:
        pass

    @abstractmethod
    async def close_session(
        self,
        gamesession_id: uuid.UUID,
        final_date: datetime,
        final_boardgame_id: uuid.UUID,
        summary: str | None = None,
    ) -> None:
        pass

    @abstractmethod
    async def cancel_session(self, gamesession_id: uuid.UUID) -> None:
        pass

    @abstractmethod
    async def move_to_tie_break(self, gamesession_id: uuid.UUID) -> None:
        pass

    @abstractmethod
    async def auto_decline_pending(self, gamesession_id: uuid.UUID) -> None:
        pass

    @abstractmethod
    async def withdraw_participant(self, gamesession_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """Mark `user_id` as declined and drop their date/game votes, in one
        transaction. Returns False if the user is not a participant."""
        pass

    @abstractmethod
    async def replace_session_date_votes(
        self, gamesession_id: uuid.UUID, user_id: uuid.UUID, option_ids: List[uuid.UUID]
    ) -> None:
        """Atomically replace every date-poll vote of `user_id` with one vote
        per option in `option_ids` (an empty list clears the user's votes).
        Callers validate the option ids."""
        pass

    @abstractmethod
    async def replace_session_game_votes(
        self,
        gamesession_id: uuid.UUID,
        user_id: uuid.UUID,
        votes: List[tuple[uuid.UUID, List[uuid.UUID]]],
    ) -> None:
        """Atomically replace every game-poll vote of `user_id` with `votes`,
        a list of (option_id, expansion_ids). Callers validate the ids."""
        pass

    @abstractmethod
    async def add_date_poll_option(
        self, session_id: uuid.UUID, option: DateOptionDb
    ) -> None:
        pass

    @abstractmethod
    async def remove_date_poll_option(
        self, session_id: uuid.UUID, option_id: uuid.UUID
    ) -> None:
        pass

    @abstractmethod
    async def add_game_poll_option(
        self, session_id: uuid.UUID, option: GameOptionDb
    ) -> None:
        pass

    @abstractmethod
    async def remove_game_poll_option(
        self, session_id: uuid.UUID, option_id: uuid.UUID
    ) -> None:
        pass

    @abstractmethod
    async def delete_by_group(self, group_id: uuid.UUID) -> None:
        pass

    @abstractmethod
    async def erase_user(
        self, gamesession_id: uuid.UUID, user_id: uuid.UUID, new_creator_id: uuid.UUID
    ) -> None:
        """Remove `user_id` from the participants and from every vote, and give
        the session to `new_creator_id` if they created it (F6-06). Unlike
        `withdraw_participant`, no entry is left behind."""
        pass

    @abstractmethod
    async def find_created_by(self, user_id: uuid.UUID, limit: int) -> List[GameSessionDb]:
        """The sessions created by `user_id`, whether or not they are still among
        the participants (account deletion: the foreign key on `created_by`
        refuses to delete a user who still created a session, F4-14)."""
        pass
