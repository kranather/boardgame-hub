# PlayGroup Models
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict


class PlayGroupMember(BaseModel):
    user_id: str
    role: Literal["admin", "member"]
    joined_at: str


class PlayGroupInvitation(BaseModel):
    id: str
    code: str
    created_by: str
    created_at: str
    used: bool = False
    used_by: Optional[str] = None


class PlayGroupCreate(BaseModel):
    name: str


class PlayGroupResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    members: List[PlayGroupMember]
    invitations: List[PlayGroupInvitation] = []
    created_at: str
    created_by: str


class PlayGroupUpdate(BaseModel):
    name: Optional[str] = None
