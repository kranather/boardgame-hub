import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from app.models.common import DeletedResponse, MessageResponse
from app.helpers.helper_user_service import get_current_user

from app.models.boardgame import BoardGameResponse, LibraryGameResponse, UserLibraryResponse
from app.dependencies import (
    get_boardgames_repository,
    get_import_job_repository,
    get_user_libraries_repository,
)
from app.repositories.abstractions.import_job_repository import ImportJobRepository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.models.user import UserResponse
from app.repositories.models.boardgame_repo import BoardGameFilter


library_router = APIRouter(prefix="/library", tags=["library"])

# ==================== USER LIBRARY ENDPOINTS ====================


@library_router.get("/", response_model=UserLibraryResponse)
async def get_my_library(
    search: str | None = None,
    players: int | None = Query(None, ge=1),
    best_only: bool = False,
    # kept for apps that still send them; the web app sends `players` (GH-13)
    min_players: int | None = None,
    max_players: int | None = None,
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    current_user_id = current_user.id
    library = await user_libraries_repo.get_by_user_id(current_user_id)
    if not library or not library.games:
        return UserLibraryResponse(games=[], total=0)

    game_ids = [g.boardgame_id for g in library.games]

    boardgame_filter = BoardGameFilter(game_ids=game_ids)

    if search:
        boardgame_filter.canonical_name = search
    if players:
        boardgame_filter.players = players
        boardgame_filter.best_only = best_only
    if min_players:
        boardgame_filter.min_players = min_players
    if max_players:
        boardgame_filter.max_players = max_players

    games = await boardgames_repo.find_all(boardgame_filter, 500)
    visibility = {g.boardgame_id: g.is_visible for g in library.games}
    return UserLibraryResponse(
        games=[
            LibraryGameResponse(
                **BoardGameResponse.model_validate(g).model_dump(),
                is_visible=visibility.get(g.id, True),
            )
            for g in games
        ],
        total=len(games),
    )


@library_router.delete("/", response_model=DeletedResponse)
async def clear_my_library(
    current_user: UserResponse = Depends(get_current_user),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
    import_jobs_repo: ImportJobRepository = Depends(get_import_job_repository),
):
    """Remove every game from the caller's library (GH-9). The catalogue and
    the sessions are not touched. Refused while a BGG collection import is
    running, which would fill the library again."""
    job = await import_jobs_repo.get(current_user.id)
    if job is not None and job.status == "running":
        raise HTTPException(status_code=409, detail="Import in progress")

    removed = await user_libraries_repo.clear(current_user.id)
    return DeletedResponse(deleted=removed)


@library_router.post("/{game_id}", response_model=MessageResponse)
async def add_to_library(
    game_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    boardgame_id = game_id
    current_user_id = current_user.id

    game = await boardgames_repo.get_by_id(boardgame_id)
    if not game:
        raise HTTPException(status_code=404, detail="BoardGame not found")

    library = await user_libraries_repo.get_by_user_id(current_user_id)
    if library and any(g.boardgame_id == boardgame_id for g in library.games or []):
        raise HTTPException(status_code=400, detail="Game already in library")

    await user_libraries_repo.add_boardgame(current_user_id, boardgame_id, True)

    return {"message": "Game added to library"}


@library_router.delete("/{game_id}", response_model=MessageResponse)
async def remove_from_library(
    game_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    boardgame_id = game_id
    current_user_id = current_user.id

    await user_libraries_repo.remove_boardgame(current_user_id, boardgame_id)

    return {"message": "Game removed from library"}


@library_router.patch("/{game_id}/visibility", response_model=MessageResponse)
async def toggle_visibility(
    game_id: uuid.UUID,
    visible: bool = Query(...),
    current_user: UserResponse = Depends(get_current_user),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    # Previously used the game id as the user id: the library lookup never
    # matched and the endpoint always failed with a 500.
    updated = await user_libraries_repo.set_visibility(current_user.id, game_id, visible)
    if not updated:
        raise HTTPException(status_code=404, detail="Game not in library")

    return {"message": "Visibility updated"}
