from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException
from app.helpers.helper_user_service import get_current_user
from app.helpers.helper_service import generate_id, generate_uuid, now_iso
from app.models.playgroup import (
    PlayGroupCreateRequest,
    PlayGroupInvitationResponse,
    PlayGroupMemberColorUpdate,
    PlayGroupResponse,
    PlayGroupUpdate,
)

from app.dependencies import get_playgroups_repository
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.models.user import UserResponse
from app.repositories.models.playgroup_repo import (
    NewPlayGroupDb,
    PlayGroupInvitationDb,
    UpdatePlayGroupDb,
    PlayGroupMemberDb,
    PlayGroupMemberRole,
)

playgroups_router = APIRouter(prefix="/playgroups", tags=["playgroups"])

# ==================== PLAYGROUP ENDPOINTS ====================


@playgroups_router.post("/", response_model=PlayGroupResponse)
async def create_playgroup(
    data: PlayGroupCreateRequest,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    playgroup_id = generate_uuid()
    current_user_id = current_user.id

    current_user_member = PlayGroupMemberDb(
        user_id=current_user_id,
        role=PlayGroupMemberRole.ROLE_ADMIN,
        joined_at=now_iso(),
        preferred_color=current_user.preferred_color,
    )

    new_group = NewPlayGroupDb(
        id=playgroup_id,
        name=data.name,
        members=[current_user_member],
        created_by=current_user_id,
        created_at=now_iso(),
        invitations=[],
    )

    await playgroups_repo.create(new_group)

    playgroup = await playgroups_repo.get_by_id(playgroup_id)
    if playgroup is None:
        # todo: pay attention here because it could be very problematic. Log and raise another exception maybe?
        raise HTTPException(404, "PlayGroup not found")

    return PlayGroupResponse.model_validate(playgroup)


@playgroups_router.get("/", response_model=List[PlayGroupResponse])
async def get_playgroups(
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    playgroups = await playgroups_repo.get_user_playgroups(current_user.id, 100)

    return [PlayGroupResponse.model_validate(playgroup) for playgroup in playgroups]


@playgroups_router.get("/{group_id}", response_model=PlayGroupResponse)
async def get_playgroup(
    group_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    current_user_id = current_user.id
    group_id_uuid = group_id#uuid.UUID(group_id)

    playgroup = await playgroups_repo.get_by_id(group_id_uuid)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(member.user_id == current_user_id for member in playgroup.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")
    return PlayGroupResponse.model_validate(playgroup)


@playgroups_router.patch("/{playgroup_id}", response_model=PlayGroupResponse)
async def update_playgroup(
    playgroup_id: uuid.UUID,
    data: PlayGroupUpdate,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(playgroup_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    member = next((m for m in playgroup.members if m.user_id == current_user_id), None)
    if not member or member.role != PlayGroupMemberRole.ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can update the group")

    update_data = data.model_dump()
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")

    update_data_db = UpdatePlayGroupDb.model_validate(update_data)
    if update_data:
        await playgroups_repo.update(playgroup_id, update_data_db)

    updated_playgroup = await playgroups_repo.get_by_id(playgroup_id)
    return PlayGroupResponse.model_validate(updated_playgroup)


@playgroups_router.post(
    "/{group_id}/invitations", response_model=PlayGroupInvitationResponse
)
async def create_invitation(
    group_id: str,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    playgroup_id = uuid.UUID(group_id)
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(playgroup_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    member = next((m for m in playgroup.members if m.user_id == current_user_id), None)
    if not member or member.role != PlayGroupMemberRole.ROLE_ADMIN:
        raise HTTPException(
            status_code=403, detail="Only admins can create invitations"
        )

    invitation_id = generate_uuid()
    invitation_code = str(uuid.uuid4())[:8].upper()

    invitation_db = PlayGroupInvitationDb(
        id=invitation_id,
        code=invitation_code,
        created_by=current_user_id,
        created_at=now_iso(),
        used=False,
        used_by=None,
    )

    await playgroups_repo.add_invitation(playgroup_id, invitation_db)

    return PlayGroupInvitationResponse.model_validate(invitation_db)


@playgroups_router.post("/join/{invite_code}")
async def join_playgroup(
    invite_code: str,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_invite_code(invite_code)
    if not playgroup:
        raise HTTPException(status_code=404, detail="Invalid or expired invitation")

    if any(m.user_id == current_user_id for m in playgroup.members):
        raise HTTPException(
            status_code=400, detail="Already a member of this PlayGroup"
        )

    new_member = PlayGroupMemberDb(
        user_id=current_user_id,
        role=PlayGroupMemberRole.ROLE_MEMBER,
        joined_at=now_iso(),
        preferred_color=current_user.preferred_color,
    )
    await playgroups_repo.add_playgroups_member(
        playgroup.id, invite_code, new_member, current_user_id
    )

    updated = await playgroups_repo.get_by_id(playgroup.id)

    return PlayGroupResponse.model_validate(updated)


@playgroups_router.delete("/{group_id}/members/{user_id}")
async def remove_member(
    group_id: str,
    user_id: str,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    playgroup_id = uuid.UUID(group_id)
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(playgroup_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    current_member = next(
        (m for m in playgroup.members if m.user_id == current_user_id), None
    )
    if not current_member or current_member.role != PlayGroupMemberRole.ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can remove members")

    if user_id == current_user_id:
        raise HTTPException(status_code=400, detail="Cannot remove yourself")

    await playgroups_repo.remove_playgroups_member(playgroup_id, current_user_id)
    return {"message": "Member removed"}


@playgroups_router.patch("/{group_id}/members/me/color", response_model=PlayGroupResponse)
async def update_my_color(
    group_id: uuid.UUID,
    data: PlayGroupMemberColorUpdate,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(group_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(m.user_id == current_user_id for m in playgroup.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")

    await playgroups_repo.update_member_color(group_id, current_user_id, data.preferred_color)

    updated = await playgroups_repo.get_by_id(group_id)
    return PlayGroupResponse.model_validate(updated)


@playgroups_router.patch("/{group_id}/members/{user_id}/promote")
async def promote_member(
    group_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    playgroup_id = group_id
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(playgroup_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    current_member = next(
        (m for m in playgroup.members if m.user_id == current_user_id), None
    )
    if not current_member or current_member.role != PlayGroupMemberRole.ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can promote members")

    await playgroups_repo.promote_admin_playgroups_member(playgroup_id, user_id)

    # todo: replace with an hardly typed model
    return {"message": "Member promoted to admin"}
