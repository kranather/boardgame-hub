# PlayGroup Models
from datetime import datetime
from typing import List
import uuid
from pydantic import BaseModel, ConfigDict

from app.repositories.models.playgroup_repo import PlayGroupMemberRole


class PlayGroupMember(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    user_id: uuid.UUID
    role: PlayGroupMemberRole
    joined_at: datetime
    # colour chosen for this group; `color` below is the one to draw
    preferred_color: str | None = None
    # Profile of the user, filled by the API (F4-08): the frontend needs no
    # GET /users/{id} per member. None only if the user no longer exists.
    nickname: str | None = None
    avatar_url: str | None = None
    # group colour, else the user's global colour
    color: str | None = None


class PlayGroupInvitation(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    code: str
    created_by: uuid.UUID
    created_at: datetime
    used: bool = False
    used_by: uuid.UUID| None = None


class PlayGroupCreateRequest(BaseModel):
    name: str


class PlayGroupResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    name: str
    members: List[PlayGroupMember]
    invitations: List[PlayGroupInvitation] = []
    created_at: datetime
    created_by: uuid.UUID
    
class PlayGroupInvitationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    code: str
    used: bool = False


class PlayGroupUpdate(BaseModel):
    name: str


class PlayGroupMemberColorUpdate(BaseModel):
    preferred_color: str
