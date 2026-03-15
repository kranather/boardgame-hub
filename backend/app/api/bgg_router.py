import logging
import xml.etree.ElementTree as ET

from fastapi import APIRouter, Depends, HTTPException
import httpx
from app.helpers.helper_user_service import get_current_user
from app.helpers.helper_service import generate_id, now_iso

from app.config import BGG_API_TOKEN, BGG_URL_COLLECTION, BGG_URL_SEARCH, BGG_URL_THING
from app.models.boardgame import BoardGameResponse
from app.helpers.helper_game_service import find_matching_game, merge_game_metadata
from app.models.bgg import CollectionImportResponse
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.dependencies import get_boardgames_repository
from app.dependencies import get_user_libraries_repository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
logger = logging.getLogger(__name__)
bgg_router = APIRouter(prefix="/bgg", tags=["bgg"])


def get_bgg_headers():
    """Get headers for BGG API requests, including token if configured."""
    headers = {"User-Agent": "BoardGameHub/1.0", "Accept": "application/xml"}
    if BGG_API_TOKEN:
        headers["Authorization"] = f"Bearer {BGG_API_TOKEN}"
    return headers


# ==================== BGG IMPORT ====================


@bgg_router.get("/status")
async def bgg_status():
    """Check BGG API configuration status."""
    return {
        "token_configured": bool(BGG_API_TOKEN),
        "message": (
            "BGG API token is configured"
            if BGG_API_TOKEN
            else "BGG API token not configured. Set BGG_API_TOKEN in .env file."
        ),
    }


@bgg_router.get("/search")
async def search_bgg(query: str):
    import asyncio

    if not BGG_API_TOKEN:
        raise HTTPException(
            status_code=503,
            detail="BGG API token not configured. Please set BGG_API_TOKEN in server configuration.",
        )

    headers = get_bgg_headers()
    async with httpx.AsyncClient(timeout=30.0) as client:
        for attempt in range(3):
            try:
                response = await client.get(
                    BGG_URL_SEARCH,
                    params={"query": query, "type": "boardgame"},
                    follow_redirects=True,
                    headers=headers,
                )
                if response.status_code == 200:
                    break
                if response.status_code == 202:  # BGG queued request
                    await asyncio.sleep(2)
                    continue
                if response.status_code == 401:
                    raise HTTPException(
                        status_code=401, detail="BGG API token is invalid or expired"
                    )
                logger.warning(f"BGG returned status {response.status_code}")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"BGG search attempt {attempt + 1} failed: {e}")
            if attempt < 2:
                await asyncio.sleep(1)
        else:
            raise HTTPException(
                status_code=502, detail="BGG API temporarily unavailable"
            )

        root = ET.fromstring(response.content)
        results = []
        for item in root.findall("item")[:20]:
            name_elem = item.find("name")
            year_elem = item.find("yearpublished")
            results.append(
                {
                    "bgg_id": item.get("id"),
                    "name": (
                        name_elem.get("value") if name_elem is not None else "Unknown"
                    ),
                    "year": year_elem.get("value") if year_elem is not None else None,
                }
            )
        return results


@bgg_router.post("/import/{bgg_id}", response_model=BoardGameResponse)
async def import_from_bgg(
    bgg_id: str,
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    if not BGG_API_TOKEN:
        raise HTTPException(
            status_code=503,
            detail="BGG API token not configured. Please set BGG_API_TOKEN in server configuration.",
        )

    # First fetch game data from BGG
    headers = get_bgg_headers()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            BGG_URL_THING,
            params={"id": bgg_id, "stats": 1},
            follow_redirects=True,
            headers=headers,
        )
        if response.status_code == 401:
            raise HTTPException(
                status_code=401, detail="BGG API token is invalid or expired"
            )
        if response.status_code != 200:
            raise HTTPException(status_code=502, detail="BGG API error")

        root = ET.fromstring(response.content)
        item = root.find("item")
        if item is None:
            raise HTTPException(status_code=404, detail="Game not found on BGG")

        name = item.find("name[@type='primary']")
        name_value = name.get("value") if name is not None else "Unknown"

        # Extract all BGG data
        min_players_elem = item.find("minplayers")
        max_players_elem = item.find("maxplayers")
        playing_time_elem = item.find("playingtime")
        image_elem = item.find("image")
        description_elem = item.find("description")
        year_elem = item.find("yearpublished")

        weight = None
        stats = item.find("statistics/ratings/averageweight")
        if stats is not None:
            try:
                weight = float(stats.get("value", 0))
            except:
                pass

        # Get categories (boardgamecategory)
        categories = []
        for link in item.findall("link[@type='boardgamecategory']"):
            categories.append(link.get("value"))

        # Get mechanics/genres (boardgamemechanic)
        genres = []
        for link in item.findall("link[@type='boardgamemechanic']"):
            genres.append(link.get("value"))

        best_counts = []
        poll = item.find("poll[@name='suggested_numplayers']")
        if poll is not None:
            for results in poll.findall("results"):
                numplayers = results.get("numplayers")
                best_result = results.find("result[@value='Best']")
                if best_result is not None and numplayers is not None and int(best_result.get("numvotes", 0)) > 0:
                    try:
                        best_counts.append(int(numplayers.replace("+", "")))
                    except:
                        pass

        bgg_data = {
            "bgg_id": bgg_id,
            "canonical_name": name_value,
            "min_players": (
                int(min_players_elem.get("value"))
                if min_players_elem is not None
                else None
            ),
            "max_players": (
                int(max_players_elem.get("value"))
                if max_players_elem is not None
                else None
            ),
            "best_player_count": best_counts,
            "genres": genres[:10],
            "categories": categories[:10],
            "weight": weight,
            "playing_time": (
                int(playing_time_elem.get("value"))
                if playing_time_elem is not None
                else None
            ),
            "year_released": (
                int(year_elem.get("value")) if year_elem is not None else None
            ),
            "image_url": image_elem.text if image_elem is not None else None,
            "description": (
                description_elem.text[:500]
                if description_elem is not None and description_elem.text
                else None
            ),
        }

    # Check for existing game (by BGG ID or name) - DEDUPLICATION
    existing = await find_matching_game(
        name_value, bgg_id, boardgames_repo=boardgames_repo
    )

    if existing:
        # Game exists - merge BGG data (manual data takes priority)
        merge_update = await merge_game_metadata(
            existing, "boardgamegeek", bgg_data, bgg_id
        )

        if "$set" in merge_update or "$push" in merge_update:
            await boardgames_repo.update(existing["id"], merge_update)

        # Add to user's library if not already there
        library = await user_libraries_repo.get_by_user_id(current_user["id"])
        if not library or not any(
            g["board_game_id"] == existing["id"] for g in library.get("games", [])
        ):
            await user_libraries_repo.add_boardgame(
                current_user["id"], existing["id"], True
            )

        # Return updated game
        updated_game = await boardgames_repo.get_by_id(existing["id"])
        return BoardGameResponse(**updated_game)

    # No existing game - create new
    game_id = generate_id()
    game = {
        "id": game_id,
        "canonical_name": name_value,
        "min_players": bgg_data["min_players"],
        "max_players": bgg_data["max_players"],
        "best_player_count": bgg_data["best_player_count"],
        "genres": bgg_data["genres"],
        "categories": bgg_data["categories"],
        "weight": bgg_data["weight"],
        "playing_time": bgg_data["playing_time"],
        "year_released": bgg_data["year_released"],
        "image_url": bgg_data["image_url"],
        "description": bgg_data["description"],
        "metadata_sources": [
            {
                "source": "boardgamegeek",
                "data": {"bgg_id": bgg_id},
                "last_updated": now_iso(),
            }
        ],
        "bgg_id": bgg_id,
        "created_at": now_iso(),
    }

    await boardgames_repo.create(game)

    # Add to user's library
    await user_libraries_repo.add_boardgame(current_user["id"], game_id, True)

    return BoardGameResponse(**game)


# ==================== BGG COLLECTION IMPORT ====================


@bgg_router.post("/import-collection", response_model=CollectionImportResponse)
async def import_bgg_collection(
    current_user: dict = Depends(get_current_user),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
    user_libraries_repo: UserLibrariesRepository = Depends(
        get_user_libraries_repository
    ),
):
    """Import user's entire BGG collection using their BGG username from settings."""
    import asyncio

    if not BGG_API_TOKEN:
        raise HTTPException(
            status_code=503,
            detail="BGG API token not configured. Please set BGG_API_TOKEN in server configuration.",
        )

    # Check if user has BGG username set
    bgg_username = current_user.get("bgg_username")
    if not bgg_username:
        raise HTTPException(
            status_code=400,
            detail="BGG username not set. Please set your BoardGameGeek username in Settings first.",
        )

    headers = get_bgg_headers()

    # Fetch collection from BGG (with retries for 202 queued responses)
    async with httpx.AsyncClient(timeout=60.0) as client:
        collection_xml = None
        for attempt in range(5):
            try:
                response = await client.get(
                    BGG_URL_COLLECTION,
                    params={"username": bgg_username, "own": 1, "stats": 1},
                    follow_redirects=True,
                    headers=headers,
                )
                if response.status_code == 200:
                    collection_xml = response.content
                    break
                elif response.status_code == 401:
                    raise HTTPException(
                        status_code=401, detail="BGG API token is invalid or expired"
                    )
                elif response.status_code == 202:
                    # BGG queues collection requests, need to retry
                    logger.info(f"BGG collection request queued, attempt {attempt + 1}")
                    await asyncio.sleep(3)
                    continue
                elif response.status_code == 404:
                    raise HTTPException(
                        status_code=404, detail=f"BGG user '{bgg_username}' not found"
                    )
                else:
                    logger.warning(
                        f"BGG collection returned status {response.status_code}"
                    )
            except httpx.TimeoutException:
                logger.error(f"BGG collection timeout attempt {attempt + 1}")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"BGG collection error: {e}")

            if attempt < 4:
                await asyncio.sleep(2)

        if not collection_xml:
            raise HTTPException(
                status_code=502,
                detail="BGG API temporarily unavailable. Please try again later.",
            )

    # Parse collection XML
    try:
        root = ET.fromstring(collection_xml)
    except ET.ParseError as e:
        logger.error(f"Failed to parse BGG collection XML: {e}")
        raise HTTPException(status_code=502, detail="Invalid response from BGG API")

    items = root.findall("item")
    if not items:
        return CollectionImportResponse(
            total_found=0, imported=0, skipped=0, errors=0, games=[]
        )

    imported_games = []
    skipped = 0
    errors = 0

    for item in items:
        try:
            bgg_id = item.get("objectid")
            name_elem = item.find("name")
            name = name_elem.text if name_elem is not None else "Unknown"

            # Get stats if available
            stats = item.find("stats")
            min_players = None
            max_players = None
            playing_time = None

            if stats is not None:
                min_p = stats.get("minplayers")
                max_p = stats.get("maxplayers")
                play_t = stats.get("playingtime")
                min_players = int(min_p) if min_p else None
                max_players = int(max_p) if max_p else None
                playing_time = int(play_t) if play_t else None

            # Get image
            image_elem = item.find("image")
            image_url = image_elem.text if image_elem is not None else None

            # Get year published
            year_elem = item.find("yearpublished")
            year_released = (
                int(year_elem.text)
                if year_elem is not None and year_elem.text
                else None
            )

            # Get rating/weight if available
            weight = None
            rating_elem = item.find("stats/rating/averageweight")
            if rating_elem is not None:
                try:
                    weight = float(rating_elem.get("value", 0))
                    if weight == 0:
                        weight = None
                except:
                    pass

            # Check for existing game (deduplication)
            existing = await find_matching_game(
                name, bgg_id, boardgames_repo=boardgames_repo
            )

            if existing:
                # Game exists - merge BGG data
                bgg_data = {
                    "bgg_id": bgg_id,
                    "canonical_name": name,
                    "min_players": min_players,
                    "max_players": max_players,
                    "playing_time": playing_time,
                    "image_url": image_url,
                    "weight": weight,
                    "year_released": year_released,
                    "genres": [],
                    "categories": [],
                    "best_player_count": [],
                    "description": None,
                }
                merge_update = await merge_game_metadata(
                    existing, "boardgamegeek", bgg_data, bgg_id
                )

                if "$set" in merge_update or "$push" in merge_update:
                    await boardgames_repo.update(existing["id"], merge_update)

                # Add to library if not already there
                library = await user_libraries_repo.get_by_user_id(current_user["id"])
                if not library or not any(
                    g["board_game_id"] == existing["id"]
                    for g in library.get("games", [])
                ):
                    await user_libraries_repo.add_boardgame(
                        current_user["id"], existing["id"], True
                    )
                    imported_games.append(name)
                else:
                    skipped += 1
            else:
                # Create new game
                game_id = generate_id()
                game = {
                    "id": game_id,
                    "canonical_name": name,
                    "min_players": min_players,
                    "max_players": max_players,
                    "best_player_count": [],
                    "genres": [],
                    "categories": [],
                    "weight": weight,
                    "playing_time": playing_time,
                    "year_released": year_released,
                    "image_url": image_url,
                    "description": None,
                    "metadata_sources": [
                        {
                            "source": "boardgamegeek",
                            "data": {"bgg_id": bgg_id},
                            "last_updated": now_iso(),
                        }
                    ],
                    "bgg_id": bgg_id,
                    "created_at": now_iso(),
                }
                await boardgames_repo.create(game)

                # Add to library
                await user_libraries_repo.add_boardgame(
                    current_user["id"], game_id, True
                )
                imported_games.append(name)

        except Exception as e:
            logger.error(f"Error importing game from BGG: {e}")
            errors += 1
            continue

    logger.info(
        f"BGG collection import for {bgg_username}: {len(imported_games)} imported, {skipped} skipped, {errors} errors"
    )

    return CollectionImportResponse(
        total_found=len(items),
        imported=len(imported_games),
        skipped=skipped,
        errors=errors,
        games=imported_games[:50],  # Limit response size
    )
