# PlayGroup Models
from datetime import datetime
from typing import List, Literal, Optional
import uuid
from pydantic import BaseModel, ConfigDict

from app.repositories.models.playgroup_repo import PlayGroupMemberRole


class PlayGroupMember(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    user_id: uuid.UUID
    role: PlayGroupMemberRole
    joined_at: datetime
    preferred_color: Optional[str] = None


class PlayGroupInvitation(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: uuid.UUID
    code: str
    created_by: uuid.UUID
    created_at: datetime
    used: bool = False
    used_by: Optional[uuid.UUID] = None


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
