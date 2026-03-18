from datetime import datetime, date as Date, time as Time
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
import uuid
from pydantic import BaseModel, ConfigDict

from app.helpers.helper_service import now_iso
# GameSession repository Models


class GameSessionParticipantState(Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"

#Literal["proposed", "voting", "closed", "cancelled"]    
class GameSessionState(Enum):
    PROPOSED = "proposed"
    VOTING = "voting"
    CLOSED = "closed"
    CANCELLED = "cancelled"
    
class GameSessionSelectionType(Enum):
    FIXED = "fixed"
    POLL = "poll"

class DateOptionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    date: Date
    time: Optional[Time] = None
    
class GameOptionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    boardgame_id: uuid.UUID

class PollVoteDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    user_id: uuid.UUID
    option_id: uuid.UUID
    voted_at: datetime

class GamePollDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    poll_type: Literal[ "boardgame"] = "boardgame"
    options: List[GameOptionDb]
    votes: List[PollVoteDb] = []

class DatePollDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    poll_type: Literal["date"] = "date"
    options: List[DateOptionDb]
    votes: List[PollVoteDb] = []
    

class SessionParticipantDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    user_id: uuid.UUID
    status: GameSessionParticipantState
    responded_at: Optional[datetime] = None


class GameSessionCreateDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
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
    fixed_board_game_id: Optional[uuid.UUID] = None
    game_poll: GamePollDb | None = None
    final_date: datetime | None = None
    final_board_game_id: uuid.UUID | None = None
    created_by: uuid.UUID 
    created_at: datetime = now_iso()

class GameSessionUpdateDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    status: Optional[GameSessionState] = None
    deadline: Optional[datetime] = None
    # date_selection_type: Literal["fixed", "poll"]
    # fixed_date: Optional[datetime] = None
    # game_selection_type: Literal["fixed", "poll"]


class VoteRequestDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    option_id: uuid.UUID


class ParticipantResponseDb(BaseModel):  
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    status: Literal[GameSessionParticipantState.ACCEPTED, GameSessionParticipantState.DECLINED]


class GameSessionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    play_group_id: uuid.UUID
    created_by: uuid.UUID
    status: GameSessionState
    deadline: Optional[datetime] = None
    participants: List[SessionParticipantDb]
    date_selection_type: GameSessionSelectionType
    fixed_date: Optional[datetime] = None
    date_poll: Optional[DatePollDb] = None
    game_selection_type: GameSessionSelectionType
    fixed_board_game_id: Optional[uuid.UUID] = None
    game_poll: Optional[GamePollDb] = None
    final_date: Optional[datetime] = None
    final_board_game_id: Optional[uuid.UUID] = None
    created_at: datetime
    
class GameSessionFilter(BaseModel):
    user_id: uuid.UUID
    group_id: Optional[uuid.UUID] = None
    status: Optional[GameSessionState] = None
    include_closed: bool = False
