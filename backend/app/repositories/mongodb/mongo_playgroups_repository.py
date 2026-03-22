# from typing import List
# import uuid
# from app.db import db
# from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
# from app.repositories.models.playgroup_repo import (
#     NewPlayGroupDb,
#     PlayGroupDb,
#     UpdatePlayGroupDb,
#     PlayGroupInvitationDb,
#     PlayGroupMemberDb,
#     PlayGroupMemberRole,
# )


# # todo: tO COMPLETE
# class MongoPlaygroupRepository(PlaygroupRepository):

#     async def get_by_id(self, playgroup_id: uuid.UUID) -> PlayGroupDb | None:
#         response = await db.playgroups.find_one({"id": str(playgroup_id)}, {"_id": 0})
#         return PlayGroupDb.model_validate(response)

#     async def get_by_invite_code(self, invite_code: str) -> PlayGroupDb | None:
#         response = await db.playgroups.find_one(
#             {"invitations.code": invite_code, "invitations.used": False}, {"_id": 0}
#         )
#         return PlayGroupDb.model_validate(response)

#     async def get_user_playgroups(
#         self, user_id: uuid.UUID, limit: int
#     ) -> List[PlayGroupDb]:
#         response = await db.playgroups.find(
#             {"members.user_id": str(user_id)}, {"_id": 0}
#         ).to_list(limit)
#         return [PlayGroupDb.model_validate(item) for item in response]

#     async def create(self, group: NewPlayGroupDb) -> None:
#         raw_dto = group.model_dump(mode="json")
#         await db.playgroups.insert_one(raw_dto)

#     async def update(self, group_id: uuid.UUID, update_data: UpdatePlayGroupDb) -> None:
#         update_dict = update_data.model_dump(mode="json", exclude_unset=True)
#         await db.playgroups.update_one({"id": str(group_id)}, {"$set": update_dict})

#     async def add_invitation(
#         self, group_id: uuid.UUID, invitation: PlayGroupInvitationDb
#     ) -> None:
#         update_dict = invitation.model_dump(mode="json", exclude_unset=True)
#         await db.playgroups.update_one(
#             {"id": str(group_id)}, {"$push": {"invitations": update_dict}}
#         )

#     async def add_playgroups_member(
#         self,
#         group_id: uuid.UUID,
#         invite_code: str,
#         member: PlayGroupMemberDb,
#         added_by_user_id: uuid.UUID,
#     ) -> None:
#         new_member = member.model_dump(mode="json", exclude_unset=True)
#         await db.playgroups.update_one(
#             {"id": str(group_id), "invitations.code": invite_code},
#             {
#                 "$push": {"members": new_member},
#                 "$set": {
#                     "invitations.$.used": True,
#                     "invitations.$.used_by": str(added_by_user_id),
#                 },
#             },
#         )

#     async def remove_playgroups_member(
#         self, group_id: uuid.UUID, user_id: uuid.UUID
#     ) -> None:
#         await db.playgroups.update_one(
#             {"id": str(group_id)}, {"$pull": {"members": {"user_id": str(user_id)}}}
#         )

#     # todo: insert change_role and change roles in PlayGroupMemberRole
#     async def promote_admin_playgroups_member(
#         self, group_id: uuid.UUID, user_id: uuid.UUID
#     ) -> None:
#         await db.playgroups.update_one(
#             {"id": str(group_id), "members.user_id": str(user_id)},
#             {"$set": {"members.$.role": str(PlayGroupMemberRole.ROLE_ADMIN)}},
#         )
