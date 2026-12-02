# GameSession Models
from datetime import datetime, time as Time
from typing import Dict, List, Literal
import uuid
from pydantic import BaseModel, ConfigDict

from app.repositories.models.game_session_repo import GameSessionParticipantState, GameSessionState


class PollVote(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    user_id: uuid.UUID
    option_id: uuid.UUID
    expansion_ids: List[uuid.UUID] = []
    voted_at: datetime


class GameOptionRequest(BaseModel):
    boardgame_id: uuid.UUID
    expansion_ids: List[uuid.UUID] = []


class GameOption(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID | None = None
    boardgame_id: uuid.UUID
    expansion_ids: List[uuid.UUID] = []
    
class DateOption(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID | None = None
    date: datetime
    time: Time| None = None

class GamePoll(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID | None = None
    poll_type: Literal["date", "boardgame"]
    options: List[GameOption]
    votes: List[PollVote] = []
    
class DatePoll(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    #id: uuid.UUID
    poll_type: Literal["date", "boardgame"]
    options: List[DateOption]
    votes: List[PollVote] = []

class SessionParticipant(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    user_id: uuid.UUID
    status: GameSessionParticipantState
    responded_at: datetime | None = None
    # Profile of the user, filled by the API (F4-08)
    nickname: str | None = None
    avatar_url: str | None = None
    # colour in the session's group, else the user's global colour
    color: str | None = None


class GameSessionCreateRequest(BaseModel):
    play_group_id: uuid.UUID
    date_selection_type: Literal["fixed", "poll"]
    fixed_date: datetime| None = None
    date_options: List[DateOption]| None = None
    game_selection_type: Literal["fixed", "poll"]
    fixed_boardgame_id: uuid.UUID| None = None
    fixed_expansion_ids: List[uuid.UUID] = []
    game_options: List[GameOptionRequest]| None = None
    deadline: datetime| None = None
    game_source: Literal["creator", "group"] = "creator"
    invited_user_ids: List[uuid.UUID] | None = None


class GameSessionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    play_group_id: uuid.UUID
    created_by: uuid.UUID
    status: GameSessionState
    deadline: datetime| None = None
    participants: List[SessionParticipant]
    date_selection_type: str
    fixed_date: datetime| None = None
    date_poll: DatePoll| None = None
    game_selection_type: str
    fixed_boardgame_id: uuid.UUID| None = None
    fixed_expansion_ids: List[uuid.UUID] | None = None
    game_poll: GamePoll| None = None
    final_date: datetime| None = None
    final_boardgame_id: uuid.UUID| None = None
    summary: str | None = None
    created_at: datetime


class GameSessionUpdate(BaseModel):
    status: GameSessionState| None = None


class VoteRequest(BaseModel):
    option_ids: List[uuid.UUID]
    expansion_votes: Dict[str, List[uuid.UUID]] | None = None


class ParticipantResponse(BaseModel):
    status: GameSessionParticipantState


class AddDateOptionRequest(BaseModel):
    date: datetime
    time: Time | None = None


class AddGameOptionRequest(BaseModel):
    boardgame_id: uuid.UUID
    expansion_ids: List[uuid.UUID] = []


class ForceCloseRequest(BaseModel):
    date_option_id: uuid.UUID | None = None
    boardgame_option_id: uuid.UUID | None = None


class GameSession(BaseModel):
    id: uuid.UUID
    play_group_id: uuid.UUID
    created_by: uuid.UUID
    status: GameSessionState
    deadline: datetime| None = None
    participants: List[SessionParticipant]
    date_selection_type: str
    fixed_date: datetime| None = None
    date_poll: DatePoll|None = None
    game_selection_type: str
    fixed_boardgame_id: uuid.UUID| None = None
    game_poll: GamePoll| None = None
    final_date: datetime| None = None
    final_boardgame_id: uuid.UUID| None = None
    created_at: datetime