# GameSession Models
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict


class DateOption(BaseModel):
    date: str
    time: Optional[str] = None


class PollVote(BaseModel):
    user_id: str
    option_id: str
    voted_at: str


class Poll(BaseModel):
    id: str
    poll_type: Literal["date", "boardgame"]
    options: List[Dict[str, Any]]
    votes: List[PollVote] = []


class SessionParticipant(BaseModel):
    user_id: str
    status: Literal["pending", "accepted", "declined"]
    responded_at: Optional[str] = None


class GameSessionCreateRequest(BaseModel):
    play_group_id: str
    date_selection_type: Literal["fixed", "poll"]
    fixed_date: Optional[str] = None
    date_options: Optional[List[DateOption]] = None
    game_selection_type: Literal["fixed", "poll"]
    fixed_board_game_id: Optional[str] = None
    game_options: Optional[List[str]] = None  # List of board game IDs
    deadline: Optional[str] = None
    game_source: Literal["creator", "group"] = "creator"


class GameSessionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: str
    play_group_id: str
    created_by: str
    status: Literal["proposed", "voting", "closed", "cancelled"]
    deadline: Optional[str] = None
    participants: List[SessionParticipant]
    date_selection_type: str
    fixed_date: Optional[str] = None
    date_poll: Optional[Poll] = None
    game_selection_type: str
    fixed_board_game_id: Optional[str] = None
    game_poll: Optional[Poll] = None
    final_date: Optional[str] = None
    final_board_game_id: Optional[str] = None
    created_at: str


class GameSessionUpdate(BaseModel):
    status: Optional[Literal["proposed", "voting", "closed", "cancelled"]] = None


class VoteRequest(BaseModel):
    option_id: str


class ParticipantResponse(BaseModel):
    status: Literal["accepted", "declined"]


# todo: replace this model to the rest of the code instead GameSessionResponse or simple dict
class GameSession(BaseModel):
    id: str
    play_group_id: str
    created_by: str
    status: Literal["proposed", "voting", "closed", "cancelled"]
    deadline: Optional[str] = None
    participants: List[SessionParticipant]
    date_selection_type: str
    fixed_date: Optional[str] = None
    date_poll: Optional[Poll] = None
    game_selection_type: str
    fixed_board_game_id: Optional[str] = None
    game_poll: Optional[Poll] = None
    final_date: Optional[str] = None
    final_board_game_id: Optional[str] = None
    created_at: str
    # todo: change date in a date format
