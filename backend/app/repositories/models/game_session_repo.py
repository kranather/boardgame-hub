from datetime import datetime, time as Time
from enum import Enum
from typing import List, Literal
import uuid
from pydantic import BaseModel, ConfigDict, Field

from app.helpers.helper_service import now_iso

# GameSession repository Models


class GameSessionParticipantState(Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"


class GameSessionState(Enum):
    PROPOSED = "proposed"
    VOTING = "voting"
    TIE_BREAK = "tie_break"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class GameSessionSelectionType(Enum):
    FIXED = "fixed"
    POLL = "poll"


class DateOptionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    date: datetime
    time: Time | None = None


class GameOptionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    boardgame_id: uuid.UUID
    expansion_ids: List[uuid.UUID] = []


class PollVoteDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    user_id: uuid.UUID
    option_id: uuid.UUID
    expansion_ids: List[uuid.UUID] = []
    voted_at: datetime


class GamePollDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    poll_type: Literal["boardgame"] = "boardgame"
    options: List[GameOptionDb]
    votes: List[PollVoteDb] = []


class DatePollDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    poll_type: Literal["date"] = "date"
    options: List[DateOptionDb]
    votes: List[PollVoteDb] = []


class SessionParticipantDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    user_id: uuid.UUID
    status: GameSessionParticipantState
    responded_at: datetime | None = None


class GameSessionCreateDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    play_group_id: uuid.UUID
    status: GameSessionState
    deadline: datetime | None = None
    participants: List[SessionParticipantDb]
    date_selection_type: GameSessionSelectionType
    fixed_date: datetime | None = None
    date_poll: DatePollDb | None = None
    date_options: List[DateOptionDb] | None = None
    game_selection_type: GameSessionSelectionType
    fixed_boardgame_id: uuid.UUID | None = None
    fixed_expansion_ids: List[uuid.UUID] = []
    game_poll: GamePollDb | None = None
    final_date: datetime | None = None
    final_boardgame_id: uuid.UUID | None = None
    summary: str | None = None
    created_by: uuid.UUID
    created_at: datetime = Field(default_factory=now_iso)


class GameSessionUpdateDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    status: GameSessionState | None = None
    deadline: datetime | None = None


class VoteRequestDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    option_id: uuid.UUID


class ParticipantResponseDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    status: Literal[
        GameSessionParticipantState.ACCEPTED, GameSessionParticipantState.DECLINED
    ]


class GameSessionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    play_group_id: uuid.UUID
    created_by: uuid.UUID
    status: GameSessionState
    deadline: datetime | None = None
    participants: List[SessionParticipantDb]
    date_selection_type: GameSessionSelectionType
    fixed_date: datetime | None = None
    date_poll: DatePollDb | None = None
    game_selection_type: GameSessionSelectionType
    fixed_boardgame_id: uuid.UUID | None = None
    fixed_expansion_ids: List[uuid.UUID] | None = None
    game_poll: GamePollDb | None = None
    final_date: datetime | None = None
    final_boardgame_id: uuid.UUID | None = None
    summary: str | None = None
    created_at: datetime


class GameSessionFilter(BaseModel):
    user_id: uuid.UUID
    group_id: uuid.UUID | None = None
    status: GameSessionState | None = None
    include_closed: bool = False
