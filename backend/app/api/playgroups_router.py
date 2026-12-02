import logging
from typing import List
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from app.helpers import rate_limit
from app.helpers.member_profiles import group_response, group_responses
from app.models.common import MessageResponse
from app.helpers.helper_user_service import get_current_user
from app.helpers.helper_service import GROUP_NAME_MAX_LENGTH, clean_group_name, generate_uuid, now_iso
from app.models.playgroup import (
    PlayGroupCreateRequest,
    PlayGroupInvitationResponse,
    PlayGroupMemberColorUpdate,
    PlayGroupResponse,
    PlayGroupUpdate,
)

from app.dependencies import (
    get_boardgames_repository,
    get_gamesessions_repository,
    get_oauth_token_repository,
    get_playgroups_repository,
    get_user_repository,
    get_notifications_repository,
)
from app.services.game_session_service import withdraw_from_group_sessions
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.abstractions.notifications_repository import NotificationsRepository
from app.models.user import UserResponse
from app.repositories.models.playgroup_repo import (
    NewPlayGroupDb,
    PlayGroupInvitationDb,
    UpdatePlayGroupDb,
    PlayGroupMemberDb,
    PlayGroupMemberRole,
)
from app.repositories.models.notification_repo import (
    InviteResponse,
    NewNotificationDb,
    NotificationDataDb,
    NotificationType,
)
from app.services.email_services import EmailService

playgroups_router = APIRouter(prefix="/playgroups", tags=["playgroups"])

logger = logging.getLogger(__name__)


def _validated_group_name(name: str) -> str:
    cleaned = clean_group_name(name)
    if cleaned is None:
        raise HTTPException(
            status_code=400,
            detail=f"Group name must be 1-{GROUP_NAME_MAX_LENGTH} characters, without line breaks",
        )
    return cleaned

# ==================== PLAYGROUP ENDPOINTS ====================


@playgroups_router.post("/", response_model=PlayGroupResponse)
async def create_playgroup(
    data: PlayGroupCreateRequest,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    name = _validated_group_name(data.name)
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
        name=name,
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

    return await group_response(playgroup, users_repo)


@playgroups_router.get("/", response_model=List[PlayGroupResponse])
async def get_playgroups(
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    playgroups = await playgroups_repo.get_user_playgroups(current_user.id, 100)

    return await group_responses(playgroups, users_repo)


@playgroups_router.get("/{group_id}", response_model=PlayGroupResponse)
async def get_playgroup(
    group_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    current_user_id = current_user.id
    group_id_uuid = group_id

    playgroup = await playgroups_repo.get_by_id(group_id_uuid)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(member.user_id == current_user_id for member in playgroup.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")
    return await group_response(playgroup, users_repo)


@playgroups_router.patch("/{playgroup_id}", response_model=PlayGroupResponse)
async def update_playgroup(
    playgroup_id: uuid.UUID,
    data: PlayGroupUpdate,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(playgroup_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    member = next((m for m in playgroup.members if m.user_id == current_user_id), None)
    if not member or member.role != PlayGroupMemberRole.ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can update the group")

    update_data = {**data.model_dump(), "name": _validated_group_name(data.name)}
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")

    update_data_db = UpdatePlayGroupDb.model_validate(update_data)
    if update_data:
        await playgroups_repo.update(playgroup_id, update_data_db)

    updated_playgroup = await playgroups_repo.get_by_id(playgroup_id)
    return await group_response(updated_playgroup, users_repo)


@playgroups_router.post(
    "/{group_id}/invitations", response_model=PlayGroupInvitationResponse
)
async def create_invitation(
    group_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    playgroup_id = group_id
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


@playgroups_router.post("/join/{invite_code}", response_model=PlayGroupResponse)
async def join_playgroup(
    invite_code: str,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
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

    return await group_response(updated, users_repo)


async def _withdraw_from_sessions(
    playgroup, user_id: uuid.UUID, background_tasks: BackgroundTasks,
    gamesessions_repo, playgroups_repo, boardgames_repo,
    notifications_repo, users_repo, oauth_tokens_repo,
) -> None:
    await withdraw_from_group_sessions(
        playgroup.id, playgroup.name, user_id, background_tasks,
        gamesessions_repo=gamesessions_repo, playgroups_repo=playgroups_repo,
        boardgames_repo=boardgames_repo, notifications_repo=notifications_repo,
        users_repo=users_repo, oauth_tokens_repo=oauth_tokens_repo,
    )


@playgroups_router.delete("/{group_id}/members/{user_id}", response_model=MessageResponse)
async def remove_member(
    group_id: uuid.UUID,
    user_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(group_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    current_member = next(
        (m for m in playgroup.members if m.user_id == current_user_id), None
    )
    if not current_member or current_member.role != PlayGroupMemberRole.ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can remove members")

    # Admins leave through POST /{group_id}/leave, which enforces the
    # "last admin" guard.
    if user_id == current_user_id:
        raise HTTPException(status_code=400, detail="Cannot remove yourself")

    if not any(m.user_id == user_id for m in playgroup.members):
        raise HTTPException(status_code=404, detail="User is not a member of this group")

    await playgroups_repo.remove_playgroups_member(group_id, user_id)
    await _withdraw_from_sessions(
        playgroup, user_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        notifications_repo, users_repo, oauth_tokens_repo,
    )
    return {"message": "Member removed"}


@playgroups_router.delete("/{group_id}", response_model=MessageResponse)
async def delete_playgroup(
    group_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
):
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(group_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    current_member = next(
        (m for m in playgroup.members if m.user_id == current_user_id), None
    )
    if not current_member or current_member.role != PlayGroupMemberRole.ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can delete the group")

    # Cascade: remove all sessions of this group before deleting the group itself.
    # Orphan Google Calendar events (if any) are left as best-effort cleanup for a
    # later pass — the admin has explicitly confirmed destructive deletion.
    await gamesessions_repo.delete_by_group(group_id)
    await playgroups_repo.delete(group_id)
    return {"message": "PlayGroup deleted"}


@playgroups_router.post("/{group_id}/leave", response_model=MessageResponse)
async def leave_playgroup(
    group_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(group_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")

    current_member = next(
        (m for m in playgroup.members if m.user_id == current_user_id), None
    )
    if not current_member:
        raise HTTPException(status_code=403, detail="Not a member of this group")

    # Guard: the last admin cannot leave while other members remain — they must
    # promote someone or delete the group explicitly.
    if current_member.role == PlayGroupMemberRole.ROLE_ADMIN:
        other_admins = [
            m for m in playgroup.members
            if m.role == PlayGroupMemberRole.ROLE_ADMIN and m.user_id != current_user_id
        ]
        other_members = [m for m in playgroup.members if m.user_id != current_user_id]
        if other_members and not other_admins:
            raise HTTPException(
                status_code=400,
                detail="You are the last admin. Promote another member to admin or delete the group.",
            )

    await playgroups_repo.remove_playgroups_member(group_id, current_user_id)
    await _withdraw_from_sessions(
        playgroup, current_user_id, background_tasks,
        gamesessions_repo, playgroups_repo, boardgames_repo,
        notifications_repo, users_repo, oauth_tokens_repo,
    )
    return {"message": "Left group"}


@playgroups_router.patch("/{group_id}/members/me/color", response_model=PlayGroupResponse)
async def update_my_color(
    group_id: uuid.UUID,
    data: PlayGroupMemberColorUpdate,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    current_user_id = current_user.id

    playgroup = await playgroups_repo.get_by_id(group_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    if not any(m.user_id == current_user_id for m in playgroup.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")

    await playgroups_repo.update_member_color(group_id, current_user_id, data.preferred_color)

    updated = await playgroups_repo.get_by_id(group_id)
    return await group_response(updated, users_repo)


@playgroups_router.patch("/{group_id}/members/{user_id}/promote", response_model=MessageResponse)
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

    if not any(m.user_id == user_id for m in playgroup.members):
        raise HTTPException(status_code=404, detail="User is not a member of this group")

    await playgroups_repo.promote_admin_playgroups_member(playgroup_id, user_id)

    # todo: replace with an hardly typed model
    return {"message": "Member promoted to admin"}


# ==================== DIRECT INVITE ====================

class DirectInviteRequest(BaseModel):
    identifier: str  # nickname or email


class InviteResponseRequest(BaseModel):
    notification_id: uuid.UUID
    accepted: bool


@playgroups_router.post("/{group_id}/direct-invite", response_model=MessageResponse)
async def direct_invite(
    group_id: uuid.UUID,
    body: DirectInviteRequest,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    users_repo: UserRepository = Depends(get_user_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
):
    playgroup_id = group_id
    playgroup = await playgroups_repo.get_by_id(playgroup_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="Group not found")

    current_member = next((m for m in playgroup.members if m.user_id == current_user.id), None)
    if not current_member or current_member.role != PlayGroupMemberRole.ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can invite members")

    # The lookup answers the same for unknown users, so it must not be usable
    # to scan nicknames and emails at speed (F4-11).
    rate_limit.limit_and_count(rate_limit.DIRECT_INVITE_USER, str(current_user.id))

    # Lookup target user — silent fail if not found
    identifier = body.identifier.strip()
    target = (
        await users_repo.get_by_email(identifier)
        if "@" in identifier
        else await users_repo.get_by_nickname(identifier)
    )
    if not target or any(m.user_id == target.id for m in playgroup.members):
        return {"message": "Invite sent!"}

    # Create in-app notification for the target user
    await notifications_repo.create_new_notification(NewNotificationDb(
        id=generate_uuid(),
        user_id=target.id,
        notification_type=NotificationType.GROUP_INVITE,
        title="Group Invitation",
        message=f"{current_user.nickname} invited you to join {playgroup.name}",
        data=NotificationDataDb(
            group_id=playgroup_id,
            invited_by_user_id=current_user.id,
        ),
    ))

    # Send email if the target has email notifications enabled
    if target.notification_settings and target.notification_settings.email_enabled:
        try:
            await EmailService().send_group_invite_email(
                to=target.email,
                group_name=playgroup.name,
                invited_by=current_user.nickname,
            )
        except Exception:
            # an email failure must not block the request
            logger.exception(
                "Email %(EmailType)s to user %(RecipientId)s failed",
                {"EmailType": "group_invite", "RecipientId": str(target.id)},
            )

    return {"message": "Invite sent!"}


@playgroups_router.post("/{group_id}/invite-response", response_model=MessageResponse)
async def invite_response(
    group_id: uuid.UUID,
    body: InviteResponseRequest,
    current_user: UserResponse = Depends(get_current_user),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    users_repo: UserRepository = Depends(get_user_repository),
):
    playgroup = await playgroups_repo.get_by_id(group_id)
    if not playgroup:
        raise HTTPException(status_code=404, detail="Group not found")

    # The caller must own a GROUP_INVITE notification for *this* group:
    # without this check anyone knowing a group id could join it.
    invite = await notifications_repo.get_by_id(body.notification_id, current_user.id)
    if (
        not invite
        or invite.notification_type != NotificationType.GROUP_INVITE
        or not invite.data
        or invite.data.group_id != group_id
    ):
        raise HTTPException(status_code=404, detail="Invitation not found")
    if invite.data.invite_response is not None:
        raise HTTPException(status_code=409, detail="Invitation already answered")

    action: InviteResponse = "accepted" if body.accepted else "declined"
    # Atomic claim: a concurrent duplicate request loses here.
    if not await notifications_repo.record_invite_response(
        body.notification_id, current_user.id, action
    ):
        raise HTTPException(status_code=409, detail="Invitation already answered")

    if body.accepted and not any(m.user_id == current_user.id for m in playgroup.members):
        await playgroups_repo.add_member_direct(
            group_id,
            PlayGroupMemberDb(
                user_id=current_user.id,
                role=PlayGroupMemberRole.ROLE_MEMBER,
                joined_at=now_iso(),
                preferred_color=current_user.preferred_color,
            ),
        )

    # Notify the admin who sent the invite; fall back to every admin when the
    # inviter is unknown (older notifications) or no longer a member.
    action_title = "Invite Accepted" if body.accepted else "Invite Declined"
    inviter_id = invite.data.invited_by_user_id
    recipients = [
        m for m in playgroup.members
        if inviter_id is not None and m.user_id == inviter_id
    ] or [m for m in playgroup.members if m.role == PlayGroupMemberRole.ROLE_ADMIN]

    for recipient in recipients:
        await notifications_repo.create_new_notification(NewNotificationDb(
            id=generate_uuid(),
            user_id=recipient.user_id,
            notification_type=NotificationType.GROUP_INVITE_RESPONSE,
            title=action_title,
            message=f"{current_user.nickname} {action} the invitation to join {playgroup.name}",
            data=NotificationDataDb(group_id=group_id),
            created_at=now_iso(),
        ))

        # Send email to the recipient if enabled
        admin_user = await users_repo.get_by_id(recipient.user_id)
        if admin_user and admin_user.notification_settings and admin_user.notification_settings.email_enabled:
            try:
                await EmailService().send_group_invite_response_email(
                    to=admin_user.email,
                    invitee_nickname=current_user.nickname,
                    group_name=playgroup.name,
                    accepted=body.accepted,
                )
            except Exception:
                logger.exception(
                    "Email %(EmailType)s to user %(RecipientId)s failed",
                    {"EmailType": "group_invite_response", "RecipientId": str(admin_user.id)},
                )

    return {"message": "Response recorded"}
