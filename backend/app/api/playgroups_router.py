from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException
from app.services.helper_user_service import get_current_user
from app.services.helper_service import generate_id, now_iso
from app.models.playgroup import PlayGroupCreate, PlayGroupResponse, PlayGroupUpdate

from app.dependencies import get_playgroups_repository
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository

playgroups_router = APIRouter(prefix="/playgroups", tags=["playgroups"])

# ==================== PLAYGROUP ENDPOINTS ====================

@playgroups_router.post("/", response_model=PlayGroupResponse)
async def create_playgroup(
                    data: PlayGroupCreate, 
                    current_user: dict = Depends(get_current_user),
                    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository)):
    group_id = generate_id()
    #todo: change in hadrly typed playgroup
    group = {
        "id": group_id,
        "name": data.name,
        "members": [{
            "user_id": current_user["id"],
            "role": "admin",
            "joined_at": now_iso()
        }],
        "invitations": [],
        "created_at": now_iso(),
        "created_by": current_user["id"]
    }
    await playgroups_repo.create(group)
    return PlayGroupResponse(**group)

@playgroups_router.get("/", response_model=List[PlayGroupResponse])
async def get_playgroups(
                current_user: dict = Depends(get_current_user),
                playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository)
                ):
    groups = await playgroups_repo.get_user_playgroups(current_user["id"], 100)
    return [PlayGroupResponse(**g) for g in groups]

@playgroups_router.get("/{group_id}", response_model=PlayGroupResponse)
async def get_playgroup(
                        group_id: str, 
                        current_user: dict = Depends(get_current_user),
                        playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository)
                    ):
    group = await playgroups_repo.get_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(m["user_id"] == current_user["id"] for m in group["members"]):
        raise HTTPException(status_code=403, detail="Not a member of this group")
    return PlayGroupResponse(**group)

@playgroups_router.patch("/{group_id}", response_model=PlayGroupResponse)
async def update_playgroup(
                        group_id: str, 
                        data: PlayGroupUpdate, 
                        current_user: dict = Depends(get_current_user),
                        playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository)
                    ):
    group = await playgroups_repo.get_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    member = next((m for m in group["members"] if m["user_id"] == current_user["id"]), None)
    if not member or member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can update the group")
    
    update_data = {k: v for k, v in data.model_dump().items() if v is not None}
    if update_data:
        await playgroups_repo.update(group_id, update_data)
    
    updated = await playgroups_repo.get_by_id(group_id)
    return PlayGroupResponse(**updated)


@playgroups_router.post("/playgroups/{group_id}/invitations")
async def create_invitation(
                            group_id: str, 
                            current_user: dict = Depends(get_current_user),
                            playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository)
                        ):
    group = await playgroups_repo.get_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    member = next((m for m in group["members"] if m["user_id"] == current_user["id"]), None)
    if not member or member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can create invitations")
    
    #todo: replace with hard type
    invitation = {
        "id": generate_id(),
        "code": str(uuid.uuid4())[:8].upper(),
        "created_by": current_user["id"],
        "created_at": now_iso(),
        "used": False,
        "used_by": None
    }
    await playgroups_repo.add_invitation(group_id, invitation)
    return invitation

@playgroups_router.post("/playgroups/join/{invite_code}")
async def join_playgroup(
                            invite_code: str, 
                            current_user: dict = Depends(get_current_user),
                            playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository)
                        ):
    group = await playgroups_repo.get_by_invite_code(invite_code)
    if not group:
        raise HTTPException(status_code=404, detail="Invalid or expired invitation")
    
    if any(m["user_id"] == current_user["id"] for m in group["members"]):
        raise HTTPException(status_code=400, detail="Already a member of this group")
    
    new_member = {
        "user_id": current_user["id"],
        "role": "member",
        "joined_at": now_iso()
    }
    
    await playgroups_repo.add_playgroups_member(group["id"], invite_code, new_member, current_user["id"])
    
    updated = await playgroups_repo.get_by_id(group["id"])
    return PlayGroupResponse(**updated)

@playgroups_router.delete("/playgroups/{group_id}/members/{user_id}")
async def remove_member(
                            group_id: str, 
                            user_id: str, 
                            current_user: dict = Depends(get_current_user),
                            playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository)
                        ):
    #group = await db.playgroups.find_one({"id": group_id}, {"_id": 0})
    group = await playgroups_repo.get_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    current_member = next((m for m in group["members"] if m["user_id"] == current_user["id"]), None)
    if not current_member or current_member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can remove members")
    
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot remove yourself")
    
    await playgroups_repo.remove_playgroups_member(group_id, user_id)
    return {"message": "Member removed"}

@playgroups_router.patch("/playgroups/{group_id}/members/{user_id}/promote")
async def promote_member(
                group_id: str, 
                user_id: str, 
                current_user: dict = Depends(get_current_user),
                playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository)
                ):
    group = await playgroups_repo.get_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    
    current_member = next((m for m in group["members"] if m["user_id"] == current_user["id"]), None)
    if not current_member or current_member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can promote members")
    
    await playgroups_repo.promote_admin_playgroups_member(group_id, user_id)
    
    return {"message": "Member promoted to admin"}