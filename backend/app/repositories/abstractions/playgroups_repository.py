from abc import ABC, abstractmethod
from typing import List
import uuid

from app.repositories.models.playgroup_repo import (
    NewPlayGroupDb,
    PlayGroupDb,
    UpdatePlayGroupDb,
    PlayGroupInvitationDb,
    PlayGroupMemberDb,
)


class PlaygroupRepository(ABC):

    @abstractmethod
    async def get_by_id(self, playgroup_id: uuid.UUID) -> PlayGroupDb | None:
        pass

    @abstractmethod
    async def get_by_invite_code(self, invite_code: str) -> PlayGroupDb | None:
        pass

    @abstractmethod
    async def get_user_playgroups(
        self, user_id: uuid.UUID, limit: int
    ) -> List[PlayGroupDb]:
        pass

    @abstractmethod
    async def users_share_a_group(self, user_a: uuid.UUID, user_b: uuid.UUID) -> bool:
        """True if at least one playgroup has both users as members."""
        pass

    @abstractmethod
    async def create(self, user: NewPlayGroupDb) -> None:
        pass

    @abstractmethod
    async def update(self, group_id: uuid.UUID, update_data: UpdatePlayGroupDb) -> None:
        pass

    @abstractmethod
    async def add_invitation(
        self, group_id: uuid.UUID, invitation: PlayGroupInvitationDb
    ) -> None:
        pass

    @abstractmethod
    async def add_playgroups_member(
        self,
        group_id: uuid.UUID,
        invite_code: str,
        new_member: PlayGroupMemberDb,
        added_by_user_id: uuid.UUID,
    ) -> None:
        pass

    @abstractmethod
    async def add_member_direct(
        self, group_id: uuid.UUID, member: PlayGroupMemberDb
    ) -> None:
        pass

    @abstractmethod
    async def remove_playgroups_member(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        pass

    @abstractmethod
    async def promote_admin_playgroups_member(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        pass

    @abstractmethod
    async def update_member_color(
        self, group_id: uuid.UUID, user_id: uuid.UUID, preferred_color: str
    ) -> None:
        pass

    @abstractmethod
    async def delete(self, group_id: uuid.UUID) -> None:
        pass
