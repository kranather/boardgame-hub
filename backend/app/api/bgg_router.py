import asyncio
import logging
import uuid
import xml.etree.ElementTree as ET

from fastapi import APIRouter, Depends, HTTPException
import httpx
from app.helpers.helper_user_service import get_current_user
from app.helpers.helper_service import generate_uuid, now_iso

from app.config import BGG_API_TOKEN, BGG_URL_COLLECTION, BGG_URL_SEARCH, BGG_URL_THING
from app.models.boardgame import BoardGameResponse
from app.helpers.helper_game_service import find_matching_game, merge_game_metadata
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.dependencies import get_boardgames_repository
from app.dependencies import get_user_libraries_repository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.models.bgg import (
    BggGameData,
    BggSearchResponse,
    BggSearchResult,
    BggStatusResponse,
    CollectionImportResponse,
    ImportJobResponse,
)
from app.repositories.postgresqldb.postgres_boardgames_repository import PostgresBoardGameRepository
from app.repositories.postgresqldb.postgres_user_libraries_repository import PostgresUserLibrariesRepository
from app.repositories.models.boardgame_repo import (
    MetadataSourceDb,
    MetadataSourceType,
    NewBoardGameDb,
    RecommendType,
)
from app.models.user import UserResponse

logger = logging.getLogger(__name__)
bgg_router = APIRouter(prefix="/bgg", tags=["bgg"])

# ==================== ASYNC IMPORT JOB STORE ====================
# Keyed by str(user_id). Lives in-process memory — one entry per user.

_import_jobs: dict[str, dict] = {}

BGG_IMPORT_THROTTLE_SECONDS = 0.7  # per batch call — well within BGG limits
BGG_IMPORT_BATCH_SIZE = 20  # BGG Thing API supports up to 20 IDs per request


async def _run_collection_import(user_id_str: str, bgg_username: str) -> None:
    job = _import_jobs[user_id_str]
    # the BGG username is not logged: the user id identifies the job
    logger.info("BGG import job started for user %(UserId)s", {"UserId": user_id_str})
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            collection_xml = await _fetch_bgg_collection(client, bgg_username)

        root = ET.fromstring(collection_xml)
        items = root.findall("item")
        job["total"] = len(items)

        if not items:
            job["status"] = "done"
            logger.info("BGG import job for user %(UserId)s done: empty collection", {"UserId": user_id_str})
            return

        boardgames_repo = PostgresBoardGameRepository()
        user_libraries_repo = PostgresUserLibrariesRepository()
        user_id_uuid = uuid.UUID(user_id_str)

        # Separate items with a valid bgg_id from those without
        valid_items: list[tuple[str, ET.Element]] = []
        for item in items:
            bgg_id = item.get("objectid", "")
            if bgg_id:
                valid_items.append((bgg_id, item))
            else:
                job["errors"] += 1
                job["processed"] += 1

        # Process in batches of BGG_IMPORT_BATCH_SIZE
        chunks = [
            valid_items[i : i + BGG_IMPORT_BATCH_SIZE]
            for i in range(0, len(valid_items), BGG_IMPORT_BATCH_SIZE)
        ]

        async with httpx.AsyncClient(timeout=30.0) as client:
            for chunk in chunks:
                chunk_ids = [bgg_id for bgg_id, _ in chunk]
                try:
                    await asyncio.sleep(BGG_IMPORT_THROTTLE_SECONDS)
                    thing_items = await _fetch_bgg_things_batch(client, chunk_ids)
                    thing_by_id = {elem.get("id", ""): elem for elem in thing_items}

                    for bgg_id, _ in chunk:
                        thing_item = thing_by_id.get(bgg_id)
                        if thing_item is None:
                            logger.warning("BGG import: game %(BggId)s missing from batch response", {"BggId": bgg_id})
                            job["errors"] += 1
                            job["processed"] += 1
                            continue
                        try:
                            game_data = _parse_bgg_thing(thing_item, bgg_id)
                            game_id = await _upsert_game(game_data, boardgames_repo)
                            added = await _add_to_library_if_missing(
                                user_id_uuid, game_id, user_libraries_repo
                            )
                            if added:
                                job["imported"] += 1
                                if len(job["games"]) < 200:
                                    job["games"].append(game_data.canonical_name)
                            else:
                                job["skipped"] += 1
                        except Exception as e:
                            logger.warning(
                                "BGG import: game %(BggId)s skipped: %(Error)s",
                                {"BggId": bgg_id, "Error": f"{type(e).__name__}: {e}"},
                            )
                            job["errors"] += 1
                        finally:
                            job["processed"] += 1

                except Exception as e:
                    # Whole batch request failed — mark all items in chunk as errors
                    logger.warning(
                        "BGG import: batch of %(Count)d games failed: %(Error)s",
                        {"Count": len(chunk_ids), "Error": f"{type(e).__name__}: {e}"},
                        extra={"BggIds": chunk_ids},
                    )
                    for _ in chunk:
                        job["errors"] += 1
                        job["processed"] += 1

        job["status"] = "done"
        logger.info(
            "BGG import job for user %(UserId)s done: %(Total)d found, %(Imported)d imported, "
            "%(Skipped)d skipped, %(Errors)d errors",
            {
                "UserId": user_id_str,
                "Total": job["total"],
                "Imported": job["imported"],
                "Skipped": job["skipped"],
                "Errors": job["errors"],
            },
        )
    except Exception as e:
        logger.exception("BGG import job for user %(UserId)s failed", {"UserId": user_id_str})
        job["status"] = "error"
        job["error_message"] = str(e)


def _get_bgg_headers() -> dict:
    """Get headers for BGG API requests, including token if configured."""

    headers = {"User-Agent": "BoardGameHub/1.0", "Accept": "application/xml"}
    if BGG_API_TOKEN:
        headers["Authorization"] = f"Bearer {BGG_API_TOKEN}"
    return headers


def _require_token() -> None:
    if not BGG_API_TOKEN:
        raise HTTPException(
            status_code=503,
            detail="BGG API token not configured. Please set BGG_API_TOKEN in server configuration",
        )


# ==================== XML PARSERS ====================


def _parse_search_results(root: ET.Element) -> list[BggSearchResult]:
    results = []
    for item in root.findall("item")[:20]:
        name_elem = item.find("name")
        year_elem = item.find("yearpublished")

        bgg_id: str = item.get("id") or ""
        name: str = (
            name_elem.get("value") or "Unknown" if name_elem is not None else "Unknown"
        )
        year: str | None = year_elem.get("value") if year_elem is not None else None

        results.append(BggSearchResult(bgg_id=bgg_id, name=name, year=year))
    return results


def _parse_player_counts(item: ET.Element, max_players: int | None) -> dict[int, RecommendType] | None:
    """Parse the suggested_numplayers poll into {player_count: RecommendType}.
    The winning RecommendType for each count is the one with the most votes.
    Entries like '5+' are expanded to all counts from n+1 up to max_players."""
    poll = item.find("poll[@name='suggested_numplayers']")
    if poll is None:
        return None

    result: dict[int, RecommendType] = {}

    for results_elem in poll.findall("results"):
        numplayers = results_elem.get("numplayers", "")
        is_open = numplayers.endswith("+")

        try:
            base = int(numplayers.replace("+", ""))
        except ValueError:
            continue

        def _votes(tag: str) -> int:
            el = results_elem.find(f"result[@value='{tag}']")
            return int(el.get("numvotes", 0)) if el is not None else 0

        best_votes    = _votes("Best")
        rec_votes     = _votes("Recommended")
        not_rec_votes = _votes("Not Recommended")

        if best_votes == 0 and rec_votes == 0 and not_rec_votes == 0:
            continue

        if best_votes >= rec_votes and best_votes >= not_rec_votes:
            recommend = RecommendType.BEST
        elif rec_votes >= not_rec_votes:
            recommend = RecommendType.RECOMMENDED
        else:
            recommend = RecommendType.NOT_RECOMMENDED

        if is_open:
            # Expand '5+' to all counts from base+1 up to max_players (or base+1 if unknown)
            upper = max_players if max_players and max_players > base else base + 1
            for n in range(base + 1, upper + 1):
                result[n] = recommend
        else:
            result[base] = recommend

    return result or None


def _parse_weight(item: ET.Element) -> float | None:
    stats = item.find("statistics/ratings/averageweight")
    if stats is None:
        return None
    try:
        return float(stats.get("value", 0)) or None
    except (ValueError, TypeError):
        return None


def _parse_average_rating(item: ET.Element) -> float | None:
    elem = item.find("statistics/ratings/average")
    if elem is None:
        return None
    try:
        v = float(elem.get("value", 0))
        return round(v, 2) if v > 0 else None
    except (ValueError, TypeError):
        return None


def _get_int(elem: ET.Element | None, attr: str = "value") -> int | None:
    if elem is None:
        return None
    value = elem.get(attr)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _parse_bgg_thing(item: ET.Element, bgg_id: str) -> BggGameData:
    """Extract data of a single game from XML BGG Thing API"""
    name = item.find("name[@type='primary']")
    min_players_elem = item.find("minplayers")
    max_players_elem = item.find("maxplayers")
    playing_time_elem = item.find("playingtime")
    image_elem = item.find("image")
    description_elem = item.find("description")
    year_elem = item.find("yearpublished")

    categories: list[str] = [
        v
        for link in item.findall("link[@type='boardgamecategory']")
        if (v := link.get("value")) is not None
    ]

    genres: list[str] = [
        v
        for link in item.findall("link[@type='boardgamemechanic']")
        if (v := link.get("value")) is not None
    ]

    description = None
    if description_elem is not None and description_elem.text:
        description = description_elem.text[:500]

    # For expansions, find the parent game via inbound link
    parent_bgg_id: str | None = None
    for link in item.findall("link[@type='boardgameexpansion']"):
        if link.get("inbound") == "true":
            parent_bgg_id = link.get("id")
            break

    max_players = _get_int(max_players_elem)
    return BggGameData(
        bgg_id=bgg_id,
        canonical_name=(
            name.get("value") or "Unknown" if name is not None else "Unknown"
        ),
        min_players=_get_int(min_players_elem),
        max_players=max_players,
        player_count=_parse_player_counts(item, max_players),
        genres=genres[:10],
        categories=categories[:10],
        weight=_parse_weight(item),
        average_rating=_parse_average_rating(item),
        playing_time=_get_int(playing_time_elem),
        year_released=_get_int(year_elem),
        image_url=image_elem.text if image_elem is not None else None,
        description=description,
        subtype=item.get("type"),
        parent_bgg_id=parent_bgg_id,
    )


def _parse_collection_item(item: ET.Element) -> BggGameData | None:
    """Extract game data from BGG XML collection"""

    try:
        bgg_id = item.get("objectid") or ""
        name_elem = item.find("name")
        name = name_elem.text or "Unknown" if name_elem is not None else "Unknown"

        stats = item.find("stats")
        min_players = max_players = playing_time = None
        if stats is not None:
            min_players = int(v) if (v := stats.get("minplayers")) else None
            max_players = int(v) if (v := stats.get("maxplayers")) else None
            playing_time = int(v) if (v := stats.get("playingtime")) else None

        image_elem = item.find("image")
        year_elem = item.find("yearpublished")

        weight = None
        rating_elem = item.find("stats/rating/averageweight")
        if rating_elem is not None:
            try:
                weight = float(rating_elem.get("value", 0)) or None
            except (ValueError, TypeError):
                pass

        return BggGameData(
            bgg_id=bgg_id,
            canonical_name=name,
            min_players=min_players,
            max_players=max_players,
            playing_time=playing_time,
            year_released=(
                int(year_elem.text)
                if year_elem is not None and year_elem.text
                else None
            ),
            image_url=image_elem.text if image_elem is not None else None,
            weight=weight,
            subtype=item.get("subtype", "boardgame"),
        )
    except Exception as e:
        logger.warning(
            "BGG collection item %(BggId)s not parsed: %(Error)s",
            {"BggId": item.get("objectid", ""), "Error": f"{type(e).__name__}: {e}"},
        )
        return None


# ==================== HTTP FETCHERS ====================


async def _fetch_bgg_search(client: httpx.AsyncClient, query: str) -> ET.Element:
    headers = _get_bgg_headers()
    for attempt in range(3):
        try:
            response = await client.get(
                BGG_URL_SEARCH,
                params={"query": query, "type": "boardgame"},
                follow_redirects=True,
                headers=headers,
            )
            if response.status_code == 200:
                return ET.fromstring(response.content)
            if response.status_code == 202:
                await asyncio.sleep(2)
                continue
            if response.status_code == 401:
                raise HTTPException(
                    status_code=401, detail="Invalid or expired BGG API token"
                )
            logger.warning("BGG search responded with status %(StatusCode)d", {"StatusCode": response.status_code})
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(
                "BGG search attempt %(Attempt)d failed: %(Error)s",
                {"Attempt": attempt + 1, "Error": f"{type(e).__name__}: {e}"},
            )
        if attempt < 2:
            await asyncio.sleep(1)

    raise HTTPException(
        status_code=502, detail="BGG API temporarily unavailable"
    )


async def _fetch_bgg_thing(client: httpx.AsyncClient, bgg_id: str) -> ET.Element:
    headers = _get_bgg_headers()
    response = await client.get(
        BGG_URL_THING,
        params={"id": bgg_id, "stats": 1},
        follow_redirects=True,
        headers=headers,
    )
    if response.status_code == 401:
        raise HTTPException(
            status_code=401, detail="Invalid or expired BGG API token"
        )
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="BGG API error")

    root = ET.fromstring(response.content)
    item = root.find("item")
    if item is None:
        raise HTTPException(status_code=404, detail="Game not found on BGG")
    return item


async def _fetch_bgg_things_batch(client: httpx.AsyncClient, bgg_ids: list[str]) -> list[ET.Element]:
    """Fetch up to 20 BGG things in a single request. Returns list of <item> elements."""
    headers = _get_bgg_headers()
    response = await client.get(
        BGG_URL_THING,
        params={"id": ",".join(bgg_ids), "stats": 1},
        follow_redirects=True,
        headers=headers,
    )
    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="Invalid or expired BGG API token")
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="BGG API error")
    root = ET.fromstring(response.content)
    return root.findall("item")


async def _fetch_bgg_collection(client: httpx.AsyncClient, username: str) -> bytes:
    headers = _get_bgg_headers()
    for attempt in range(5):
        try:
            response = await client.get(
                BGG_URL_COLLECTION,
                params={"username": username, "own": 1, "stats": 1},
                follow_redirects=True,
                headers=headers,
            )
            if response.status_code == 200:
                return response.content
            if response.status_code == 401:
                raise HTTPException(
                    status_code=401, detail="Invalid or expired BGG API token"
                )
            if response.status_code == 202:
                logger.info("BGG collection queued by BGG, attempt %(Attempt)d", {"Attempt": attempt + 1})
                await asyncio.sleep(3)
                continue
            if response.status_code == 404:
                raise HTTPException(
                    status_code=404, detail=f"BGG user '{username}' not found"
                )
            logger.warning(
                "BGG collection responded with status %(StatusCode)d", {"StatusCode": response.status_code}
            )
        except httpx.TimeoutException:
            logger.warning("BGG collection timeout, attempt %(Attempt)d", {"Attempt": attempt + 1})
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(
                "BGG collection attempt %(Attempt)d failed: %(Error)s",
                {"Attempt": attempt + 1, "Error": f"{type(e).__name__}: {e}"},
            )
        if attempt < 4:
            await asyncio.sleep(2)

    raise HTTPException(
        status_code=502,
        detail="BGG API temporarily unavailable. Please try again later.",
    )


# ==================== BUSINESS LOGIC ====================


async def _upsert_game(
    game_data: BggGameData,
    boardgames_repo: BoardgamesRepository,
) -> uuid.UUID:
    """
    Look up an existing game and update it, or create a new one.
    Returns the id of the game (new or existing).
    """
    existing = await find_matching_game(
        game_data.canonical_name,
        game_data.bgg_id,
        game_data.year_released,
        boardgames_repo=boardgames_repo,
    )

    if existing:
        merge_update = await merge_game_metadata(
            existing,
            MetadataSourceType.BOARDGAMEGEEK,
            game_data.model_dump(),
            game_data.bgg_id,
        )
        if merge_update:  # "$set" in merge_update or "$push" in merge_update:
            await boardgames_repo.update(existing.id, merge_update)
        return existing.id

    game_id = generate_uuid()

    new_game = NewBoardGameDb(
        id=game_id,
        canonical_name=game_data.canonical_name,
        min_players=game_data.min_players,
        max_players=game_data.max_players,
        player_count=game_data.player_count,
        genres=game_data.genres,
        categories=game_data.categories,
        weight=game_data.weight,
        average_rating=game_data.average_rating,
        playing_time=game_data.playing_time,
        year_released=game_data.year_released,
        image_url=game_data.image_url,
        description=game_data.description,
        bgg_id=game_data.bgg_id,
        subtype=game_data.subtype,
        parent_bgg_id=game_data.parent_bgg_id,
        metadata_sources=[
            MetadataSourceDb(
                source=MetadataSourceType.BOARDGAMEGEEK,
                data={"bgg_id": game_data.bgg_id},
                last_updated=now_iso(),
            )
        ],
    )
    # create() returns the id of the row actually stored: if a concurrent
    # import inserted the same bgg_id first, that existing id is returned.
    return await boardgames_repo.create(new_game)


async def _add_to_library_if_missing(
    user_id: uuid.UUID,
    game_id: uuid.UUID,
    user_libraries_repo: UserLibrariesRepository,
) -> bool:
    """
    Add the game to the user's library if not already present.
    Returns True if added, False if already present.
    The duplicate check happens atomically inside add_boardgame().
    """
    return await user_libraries_repo.add_boardgame(user_id, game_id, True)


# ==================== BGG COLLECTION IMPORT ====================


@bgg_router.get("/status", response_model=BggStatusResponse)
async def bgg_status():
    return BggStatusResponse(
        token_configured=bool(BGG_API_TOKEN),
        message=(
            "BGG API token configurato"
            if BGG_API_TOKEN
            else "BGG API token not configured. Set BGG_API_TOKEN in the .env file."
        ),
    )


@bgg_router.get("/search", response_model=BggSearchResponse)
async def search_bgg(
    query: str, current_user: UserResponse = Depends(get_current_user)
):
    _require_token()
    async with httpx.AsyncClient(timeout=30.0) as client:
        root = await _fetch_bgg_search(client, query)
    results = _parse_search_results(root)
    return BggSearchResponse(results=results, total=len(results))


@bgg_router.post("/import/{bgg_id}", response_model=BoardGameResponse)
async def import_from_bgg(
    bgg_id: str,
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    _require_token()

    async with httpx.AsyncClient(timeout=30.0) as client:
        item = await _fetch_bgg_thing(client, bgg_id)

    game_data = _parse_bgg_thing(item, bgg_id)
    game_id = await _upsert_game(game_data, boardgames_repo)
    await _add_to_library_if_missing(current_user.id, game_id, user_libraries_repo)

    updated_game = await boardgames_repo.get_by_id(game_id)
    return BoardGameResponse.model_validate(updated_game)


@bgg_router.post("/import-collection/start", response_model=ImportJobResponse)
async def start_import_collection(
    current_user: UserResponse = Depends(get_current_user),
):
    """Start an async BGG collection import. Returns immediately; poll /status for progress."""
    _require_token()

    if not current_user.bgg_username:
        raise HTTPException(
            status_code=400,
            detail="BGG username not set. Configure it in settings.",
        )

    user_id_str = str(current_user.id)
    existing = _import_jobs.get(user_id_str)
    if existing and existing["status"] == "running":
        raise HTTPException(status_code=409, detail="Import already in progress")

    _import_jobs[user_id_str] = {
        "status": "running",
        "total": 0,
        "processed": 0,
        "imported": 0,
        "skipped": 0,
        "errors": 0,
        "games": [],
        "error_message": None,
    }

    asyncio.create_task(_run_collection_import(user_id_str, current_user.bgg_username))
    return ImportJobResponse(**_import_jobs[user_id_str])


@bgg_router.get("/import-collection/status", response_model=ImportJobResponse)
async def get_import_status(
    current_user: UserResponse = Depends(get_current_user),
):
    """Return the current import job status for the authenticated user."""
    job = _import_jobs.get(str(current_user.id))
    if not job:
        return ImportJobResponse(status="idle")
    return ImportJobResponse(**job)


@bgg_router.post("/import-collection/acknowledge")
async def acknowledge_import(
    current_user: UserResponse = Depends(get_current_user),
):
    """Clear a completed import job and return its final result."""
    user_id_str = str(current_user.id)
    job = _import_jobs.pop(user_id_str, None)
    if not job:
        raise HTTPException(status_code=404, detail="No import to confirm")
    if job["status"] == "running":
        # Put it back — user shouldn't be calling this while still running
        _import_jobs[user_id_str] = job
        raise HTTPException(status_code=409, detail="Import still in progress")
    return ImportJobResponse(**job)


@bgg_router.post("/import-collection", response_model=CollectionImportResponse)
async def import_bgg_collection(
    current_user: UserResponse = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    _require_token()

    bgg_username = current_user.bgg_username
    if not bgg_username:
        raise HTTPException(
            status_code=400,
            detail="BGG username not set. Configure it in settings.",
        )

    async with httpx.AsyncClient(timeout=60.0) as client:
        collection_xml = await _fetch_bgg_collection(client, bgg_username)

    try:
        root = ET.fromstring(collection_xml)
    except ET.ParseError as e:
        logger.error("BGG collection XML not parsed: %(Error)s", {"Error": str(e)})
        raise HTTPException(status_code=502, detail="Invalid response from BGG API")

    items = root.findall("item")
    if not items:
        return CollectionImportResponse(
            total_found=0, imported=0, skipped=0, errors=0, games=[]
        )

    imported_games: list[str] = []
    skipped = 0
    errors = 0

    for item in items:
        game_data = _parse_collection_item(item)
        if game_data is None:
            errors += 1
            continue
        try:
            game_id = await _upsert_game(game_data, boardgames_repo)
            added = await _add_to_library_if_missing(
                current_user.id, game_id, user_libraries_repo
            )
            if added:
                imported_games.append(game_data.canonical_name)
            else:
                skipped += 1
        except Exception as e:
            logger.warning(
                "BGG import: game %(BggId)s not imported: %(Error)s",
                {"BggId": game_data.bgg_id, "Error": f"{type(e).__name__}: {e}"},
            )
            errors += 1

    logger.info(
        "BGG import for user %(UserId)s done: %(Total)d found, %(Imported)d imported, "
        "%(Skipped)d skipped, %(Errors)d errors",
        {
            "UserId": str(current_user.id),
            "Total": len(items),
            "Imported": len(imported_games),
            "Skipped": skipped,
            "Errors": errors,
        },
    )

    return CollectionImportResponse(
        total_found=len(items),
        imported=len(imported_games),
        skipped=skipped,
        errors=errors,
        games=imported_games[:50],
    )
