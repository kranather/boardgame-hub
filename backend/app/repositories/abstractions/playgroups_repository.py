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

    @abstractmethod
    async def erase_user(self, group_id: uuid.UUID, user_id: uuid.UUID) -> uuid.UUID | None:
        """Remove every trace of `user_id` from the group (account deletion,
        F6-06): membership, the invitations they created, their id as the one
        who used an invitation. If no admin is left, the longest-standing
        member becomes admin; `created_by` moves to an admin if it was them.
        Returns the admin that took over what they owned, or None if the group
        has no members left."""
        pass

    @abstractmethod
    async def scrub_user_traces(self, user_id: uuid.UUID) -> List[uuid.UUID]:
        """After `erase_user`, for every group, also those the user had left
        earlier: drop the invitations they created, clear them as the user of
        an invitation, move `created_by` to an admin. Returns the groups that
        have no members at all (to be deleted by the caller). F6-06."""
        pass
