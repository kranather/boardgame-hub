from typing import List, Optional

from app.db import db
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository

class MongoPlaygroupRepository(PlaygroupRepository):

    async def get_by_id(self, playgroup_id: str) -> Optional[dict]:
        return await db.playgroups.find_one({"id": playgroup_id}, {"_id": 0})
    
    async def get_by_invite_code(self, invite_code: str ) -> Optional[dict]:
        return await db.playgroups.find_one(
                                            {"invitations.code": invite_code, "invitations.used": False},
                                            {"_id": 0}
                                        )
    
    async def get_user_playgroups(self, user_id: str , limit: int) -> List:
        return await db.playgroups.find(
                                    {"members.user_id": user_id},
                                    {"_id": 0}
                                ).to_list(limit)

    async def create(self, group: dict) -> None:
        await db.playgroups.insert_one(group)

    async def update(self, group_id:str, update_data: dict) -> None:
        await db.playgroups.update_one({"id": group_id}, {"$set": update_data})

    async def add_invitation(self, group_id: str, invitation: dict[str, any] ) -> None:
        await db.playgroups.update_one({"id": group_id}, {"$push": {"invitations": invitation}})

    async def add_playgroups_member(self, group_id: str, invite_code: str, member: dict[str,any], added_by_user_id: str) -> None:
        await db.playgroups.update_one(
                                    {"id": group_id, "invitations.code": invite_code},
                                    {
                                        "$push": {"members": member},
                                        "$set": {"invitations.$.used": True, "invitations.$.used_by": added_by_user_id}
                                    }
                                )
        
    async def remove_playgroups_member(self, group_id: str, user_id: dict ) -> None:
        await db.playgroups.update_one(
                                {"id": group_id},
                                {"$pull": {"members": {"user_id": user_id}}}
                            )
    #todo: insert change_role and change roles in Literal["admin", "user"]
    async def promote_admin_playgroups_member(self, group_id: str, user_id: str ) -> None:
        await db.playgroups.update_one(
                                    {"id": group_id, "members.user_id": user_id},
                                    {"$set": {"members.$.role": "admin"}}
                                )