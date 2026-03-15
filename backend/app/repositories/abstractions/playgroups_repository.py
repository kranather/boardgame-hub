from abc import ABC, abstractmethod
from typing import List
import uuid


class PlaygroupRepository(ABC):

    @abstractmethod
    async def get_by_id(self, playgroup_id: uuid.UUID) -> dict | None:
        pass

    @abstractmethod
    async def get_by_invite_code(self, invite_code: str) -> dict | None:
        pass

    @abstractmethod
    async def get_user_playgroups(self, user_id: uuid.UUID, limit: int) -> List:
        pass

    @abstractmethod
    async def create(self, user: dict) -> None:
        pass

    @abstractmethod
    async def update(self, group_id: uuid.UUID, update_data: dict) -> None:
        pass

    @abstractmethod
    async def add_invitation(self, group_id: uuid.UUID, invitation: dict[str, any]) -> None:
        pass

    @abstractmethod
    async def add_playgroups_member(
        self,
        group_id: uuid.UUID,
        invite_code: str,
        new_member: dict[str, any],
        added_by_user_id: str,
    ) -> None:
        pass

    @abstractmethod
    async def remove_playgroups_member(self, group_id: uuid.UUID, user_id: uuid.UUID) -> None:
        pass

    @abstractmethod
    async def promote_admin_playgroups_member(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        pass
