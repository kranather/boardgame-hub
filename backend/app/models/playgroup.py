# PlayGroup Models
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict


class PlayGroupMember(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    user_id: str
    role: Literal["admin", "member"]
    joined_at: str


class PlayGroupInvitation(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: str
    code: str
    created_by: str
    created_at: str
    used: bool = False
    used_by: Optional[str] = None


class PlayGroupCreateRequest(BaseModel):
    name: str


class PlayGroupResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)
    id: str
    name: str
    members: List[PlayGroupMember]
    invitations: List[PlayGroupInvitation] = []
    created_at: str
    created_by: str
    
class PlayGroupInvitationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: str
    code: str
    used: bool = False


class PlayGroupUpdate(BaseModel):
    name: str
