from datetime import datetime
from enum import Enum
from typing import List
import uuid

from pydantic import BaseModel, ConfigDict

from app.helpers.helper_service import now_iso

class PlayGroupMemberRole(Enum):
    ROLE_ADMIN = "admin"
    ROLE_MEMBER = "member"

class PlayGroupMemberDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    user_id: uuid.UUID
    role: PlayGroupMemberRole
    joined_at: datetime
    
class PlayGroupInvitationDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    code: str
    created_by: uuid.UUID
    created_at: datetime
    used: bool = False
    used_by: uuid.UUID | None = None
    
class PlayGroupDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    name: str
    members: List[PlayGroupMemberDb]
    invitations: List[PlayGroupInvitationDb]
    created_at: datetime
    created_by: uuid.UUID
    
class NewPlayGroupDb(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True, strict=True)
    id: uuid.UUID
    name: str
    members: List[PlayGroupMemberDb] = []
    invitations: List[PlayGroupInvitationDb] = []
    created_at: datetime = now_iso()
    created_by: uuid.UUID

class UpdatePlayGroupDb(BaseModel):
    name: str