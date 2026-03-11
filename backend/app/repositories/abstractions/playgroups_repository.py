from abc import ABC, abstractmethod
from typing import List, Optional


class PlaygroupRepository(ABC):

    @abstractmethod
    async def get_by_id(self, playgroup_id: str) -> Optional[dict]:
        pass

    @abstractmethod
    async def get_by_invite_code(self, invite_code: str) -> Optional[dict]:
        pass

    @abstractmethod
    async def get_user_playgroups(self, user_id: str, limit: int) -> List:
        pass

    @abstractmethod
    async def create(self, user: dict) -> None:
        pass

    @abstractmethod
    async def update(self, group_id: str, update_data: dict) -> None:
        pass

    @abstractmethod
    async def add_invitation(self, group_id: str, invitation: dict[str, any]) -> None:
        pass

    @abstractmethod
    async def add_playgroups_member(
        self,
        group_id: str,
        invite_code: str,
        new_member: dict[str, any],
        added_by_user_id: str,
    ) -> None:
        pass

    @abstractmethod
    async def remove_playgroups_member(self, group_id: str, user_id: dict) -> None:
        pass

    @abstractmethod
    async def promote_admin_playgroups_member(
        self, group_id: str, user_id: str
    ) -> None:
        pass
