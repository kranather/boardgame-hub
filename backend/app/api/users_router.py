import secrets
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from app.models.common import DeletedResponse, MessageResponse
from pydantic import BaseModel
from app.models.user import PublicUserResponse, UserResponse, UserUpdateRequest

from app.config import COOKIE_DOMAIN, ENVIRONMENT
from app.dependencies import (
    get_boardgames_repository,
    get_email_verification_repository,
    get_gamesessions_repository,
    get_notifications_repository,
    get_oauth_token_repository,
    get_playgroups_repository,
    get_user_libraries_repository,
    get_user_repository,
    standalone_oauth_token_repository,
    standalone_user_repository,
)
from app.helpers import google_calendar_service
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.user_repo import UserUpdateDb
from app.helpers.helper_user_service import AUTH_COOKIE_NAME, get_current_user
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.email_verification_repository import (
    EmailVerificationRepository,
)
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.abstractions.notifications_repository import NotificationsRepository
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.services import account_deletion

users_router = APIRouter(prefix="/users", tags=["users"])


@users_router.patch("/me", response_model=UserResponse)
async def update_user(
    update_data: UserUpdateRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):

    current_user_id = current_user.id
    patch = update_data.model_dump(exclude_unset=True)
    # The favourite group is a real group (the database has a foreign key on
    # it) and one of the user's own (F4-17): anything else is refused here,
    # with an answer, instead of at the database.
    if patch.get("preferred_group_id") is not None:
        group = await playgroups_repo.get_by_id(patch["preferred_group_id"])
        if group is None:
            raise HTTPException(status_code=404, detail="PlayGroup not found")
        if not any(m.user_id == current_user_id for m in group.members):
            raise HTTPException(status_code=403, detail="Not a member of this group")
    user_update_db = UserUpdateDb.model_validate(patch)
    if update_data:
        await users_repo.update(user_id=current_user_id, update_data=user_update_db)

    updated_user = await users_repo.get_by_id(current_user_id)
    if updated_user is None:
        raise HTTPException(404, "User not found")

    # Side-effect: propagate a calendar rename to Google when the user
    # has an existing app-created calendar. No-op otherwise — the next
    # calendar creation will pick up the new name automatically.
    if (
        "google_calendar_name" in patch
        and patch["google_calendar_name"]
        and updated_user.google_calendar_id
    ):
        background_tasks.add_task(
            google_calendar_service.rename_calendar,
            current_user_id, patch["google_calendar_name"],
            # runs after the request session is closed (F4-01)
            standalone_user_repository(), standalone_oauth_token_repository(),
        )

    return UserResponse.model_validate(updated_user.model_dump())


@users_router.post("/me/calendar-token", response_model=UserResponse)
async def generate_calendar_token(
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
):
    """Generate (or regenerate) a stable calendar token for the current user."""
    token = secrets.token_urlsafe(32)
    await users_repo.set_calendar_token(current_user.id, token)
    updated = await users_repo.get_by_id(current_user.id)
    if not updated:
        raise HTTPException(404, "User not found")
    return UserResponse.model_validate(updated.model_dump())


@users_router.post("/me/google-calendar/delete-past-events", response_model=DeletedResponse)
async def delete_google_calendar_past_events(
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    """Remove every event in the user's app-owned Google calendar whose
    end time is already in the past. Safe no-op when the integration is
    not set up."""
    deleted = await google_calendar_service.delete_all_past_events(
        current_user.id, users_repo, oauth_tokens_repo,
    )
    return {"deleted": deleted}


@users_router.delete("/me/google-calendar", response_model=UserResponse)
async def delete_google_calendar(
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
):
    """Delete the app-owned Google calendar for the current user. The
    local google_calendar_id is cleared, so a future session will create
    a fresh calendar."""
    await google_calendar_service.delete_calendar(
        current_user.id, users_repo, oauth_tokens_repo,
    )
    updated = await users_repo.get_by_id(current_user.id)
    if not updated:
        raise HTTPException(404, "User not found")
    return UserResponse.model_validate(updated.model_dump())


class DeleteAccountRequest(BaseModel):
    confirm_nickname: str
    # also delete the calendar the app created in the user's Google Calendar
    delete_google_calendar: bool = False


@users_router.delete("/me", response_model=MessageResponse)
async def delete_account(
    body: DeleteAccountRequest,
    response: Response,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(get_user_libraries_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    notifications_repo: NotificationsRepository = Depends(get_notifications_repository),
    oauth_tokens_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
    email_verification_repo: EmailVerificationRepository = Depends(
        get_email_verification_repository
    ),
):
    """Delete the account and all the data of the user (F6-06).

    The body must carry the user's nickname, typed by them. What happens to
    groups and sessions they leave behind: app/services/account_deletion.py.
    """
    if not account_deletion.is_confirmation_valid(current_user, body.confirm_nickname):
        raise HTTPException(status_code=400, detail="The nickname does not match")

    await account_deletion.delete_account(
        current_user,
        delete_google_calendar=body.delete_google_calendar,
        background_tasks=background_tasks,
        users_repo=users_repo,
        user_libraries_repo=user_libraries_repo,
        playgroups_repo=playgroups_repo,
        gamesessions_repo=gamesessions_repo,
        boardgames_repo=boardgames_repo,
        notifications_repo=notifications_repo,
        oauth_tokens_repo=oauth_tokens_repo,
        email_verification_repo=email_verification_repo,
    )

    # same cookie attributes as POST /auth/logout
    cookie_domain = None if ENVIRONMENT == "development" else COOKIE_DOMAIN
    response.delete_cookie(key=AUTH_COOKIE_NAME, path="/", domain=cookie_domain)
    return {"message": "Account deleted"}


@users_router.get("/{user_id}", response_model=PublicUserResponse)
async def get_user(
    user_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    users_repo: UserRepository = Depends(get_user_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
):
    """Public profile of a user who shares at least one group with the caller.

    Returns 404 (not 403) otherwise, so the endpoint cannot be used to probe
    which user ids exist. The caller's own full profile is GET /auth/me.
    """
    if user_id != current_user.id and not await playgroups_repo.users_share_a_group(
        current_user.id, user_id
    ):
        raise HTTPException(status_code=404, detail="User not found")

    user = await users_repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return PublicUserResponse.model_validate(user)
