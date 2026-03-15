from typing import List
import uuid
from app.db import db
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository

#todo: tO COMPLETE
class MongoPlaygroupRepository(PlaygroupRepository):

    async def get_by_id(self, playgroup_id: uuid.UUID) -> dict | None:
        return await db.playgroups.find_one({"id": playgroup_id}, {"_id": 0})

    async def get_by_invite_code(self, invite_code: str) -> dict | None:
        return await db.playgroups.find_one(
            {"invitations.code": invite_code, "invitations.used": False}, {"_id": 0}
        )

    async def get_user_playgroups(self, user_id: uuid.UUID, limit: int) -> List:
        return await db.playgroups.find(
            {"members.user_id": user_id}, {"_id": 0}
        ).to_list(limit)

    async def create(self, group: dict) -> None:
        await db.playgroups.insert_one(group)

    async def update(self, group_id: uuid.UUID, update_data: dict) -> None:
        await db.playgroups.update_one({"id": group_id}, {"$set": update_data})

    async def add_invitation(self, group_id: uuid.UUID, invitation: dict[str, any]) -> None:
        await db.playgroups.update_one(
            {"id": group_id}, {"$push": {"invitations": invitation}}
        )

    async def add_playgroups_member(
        self,
        group_id: uuid.UUID,
        invite_code: str,
        member: dict[str, any],
        added_by_user_id: str,
    ) -> None:
        await db.playgroups.update_one(
            {"id": group_id, "invitations.code": invite_code},
            {
                "$push": {"members": member},
                "$set": {
                    "invitations.$.used": True,
                    "invitations.$.used_by": added_by_user_id,
                },
            },
        )

    async def remove_playgroups_member(self, group_id: uuid.UUID, user_id: uuid.UUID) -> None:
        await db.playgroups.update_one(
            {"id": group_id}, {"$pull": {"members": {"user_id": user_id}}}
        )

    # todo: insert change_role and change roles in Literal["admin", "user"]
    async def promote_admin_playgroups_member(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        await db.playgroups.update_one(
            {"id": group_id, "members.user_id": user_id},
            {"$set": {"members.$.role": "admin"}},
        )
