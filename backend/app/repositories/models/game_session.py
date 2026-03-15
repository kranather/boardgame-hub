from datetime import datetime, date as Date, time as Time
from typing import Any, Dict, List, Literal, Optional
import uuid
from pydantic import BaseModel, ConfigDict

from helper_service import now_iso
# GameSession repository Models

class DateOptionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    date: Date
    time: Optional[Time] = None
    
class GameOptionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    boardgame_id = uuid.UUID 

class PollVoteDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    user_id: uuid.UUID
    option_id: uuid.UUID
    voted_at: datetime

class GamePollDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    poll_type: Literal[ "boardgame"]
    options: List[GameOptionDb]
    votes: List[PollVoteDb] = []

class DatePollDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    poll_type: Literal["date"]
    options: List[DateOptionDb]
    votes: List[PollVoteDb] = []
    

class SessionParticipantDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    user_id: uuid.UUID
    status: Literal["pending", "accepted", "declined"]
    responded_at: Optional[datetime] = None


class GameSessionCreateDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    play_group_id: uuid.UUID
    status: Literal["proposed", "voting", "closed", "cancelled"]
    deadline: Optional[datetime] = None
    participants: List[SessionParticipantDb]
    date_selection_type: Literal["fixed", "poll"]
    fixed_date: Optional[datetime] = None
    date_poll: Optional[DatePollDb] = None
    date_options: Optional[List[DateOptionDb]] = None
    game_selection_type: Literal["fixed", "poll"]
    fixed_board_game_id: Optional[uuid.UUID] = None
    game_poll: Optional[GamePollDb] = None
    final_date: Optional[datetime] = None
    final_board_game_id: Optional[uuid.UUID] = None
    created_by: uuid.UUID 
    created_at: datetime = now_iso()

class GameSessionUpdateDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    status: Optional[Literal["proposed", "voting", "closed", "cancelled"]] = None
    deadline: Optional[datetime] = None
    # date_selection_type: Literal["fixed", "poll"]
    # fixed_date: Optional[datetime] = None
    # game_selection_type: Literal["fixed", "poll"]


class VoteRequestDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    option_id: uuid.UUID


class ParticipantResponseDb(BaseModel):  
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    status: Literal["accepted", "declined"]


class GameSessionDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    play_group_id: uuid.UUID
    created_by: uuid.UUID
    status: Literal["proposed", "voting", "closed", "cancelled"]
    deadline: Optional[datetime] = None
    participants: List[SessionParticipantDb]
    date_selection_type: Literal["fixed", "poll"]
    fixed_date: Optional[datetime] = None
    date_poll: Optional[DatePollDb] = None
    game_selection_type: Literal["fixed", "poll"]
    fixed_board_game_id: Optional[uuid.UUID] = None
    game_poll: Optional[GamePollDb] = None
    final_date: Optional[datetime] = None
    final_board_game_id: Optional[uuid.UUID] = None
    created_at: datetime
    
class GameSessionFilter(BaseModel):
    user_id: uuid.UUID
    group_id: Optional[uuid.UUID] = None
    status: Optional[str] = None
    include_closed: bool = False
