# ==================== DEDUPLICATION HELPERS ====================
import re
import unicodedata

from app.helpers.helper_service import now_iso
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository


def normalize_game_name(name: str) -> str:
    """Normalize game name for deduplication matching."""
    # Convert to lowercase
    normalized = name.lower()
    # Remove accents
    normalized = (
        unicodedata.normalize("NFKD", normalized)
        .encode("ASCII", "ignore")
        .decode("ASCII")
    )
    # Remove special characters, keep only alphanumeric and spaces
    normalized = re.sub(r"[^a-z0-9\s]", "", normalized)
    # Remove common suffixes/editions
    normalized = re.sub(
        r"\b(edition|ed|deluxe|anniversary|collector|revised|second|third|2nd|3rd)\b",
        "",
        normalized,
    )
    # Collapse multiple spaces
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


async def find_matching_game(
    name: str, bgg_id: str = None, boardgames_repo=BoardgamesRepository
):
    """Find existing game by BGG ID or normalized name."""
    # First try exact BGG ID match
    if bgg_id:
        existing = await boardgames_repo.get_by_bgg_id(bgg_id=bgg_id)
        if existing:
            return existing

    # Try normalized name match
    normalized_name = normalize_game_name(name)
    # todo: check for risky method. getall games could be slow
    all_games = await boardgames_repo.get_all(1000)

    for game in all_games:
        if normalize_game_name(game["canonical_name"]) == normalized_name:
            return game

    return None


async def merge_game_metadata(
    existing_game: dict, new_source: str, new_data: dict, bgg_id: str = None
) -> dict:
    """Merge new metadata into existing game, preserving manual data priority."""
    update = {"$set": {}}

    # Add new metadata source
    new_metadata = {"source": new_source, "data": new_data, "last_updated": now_iso()}

    # Check if source already exists
    existing_sources = existing_game.get("metadata_sources", [])
    source_exists = any(s["source"] == new_source for s in existing_sources)

    if source_exists:
        # Update existing source
        for i, source in enumerate(existing_sources):
            if source["source"] == new_source:
                existing_sources[i] = new_metadata
                break
        update["$set"]["metadata_sources"] = existing_sources
    else:
        # Add new source
        update["$push"] = {"metadata_sources": new_metadata}

    # Update BGG ID if provided and not already set
    if bgg_id and not existing_game.get("bgg_id"):
        update["$set"]["bgg_id"] = bgg_id

    # For fields from BGG, only update if current value is None (manual data takes priority)
    if new_source == "boardgamegeek":
        for field in [
            "min_players",
            "max_players",
            "playing_time",
            "weight",
            "image_url",
            "description",
            "year_released",
        ]:
            if existing_game.get(field) is None and new_data.get(field) is not None:
                update["$set"][field] = new_data[field]

        # Merge genres (union of existing and new)
        existing_genres = set(existing_game.get("genres", []))
        new_genres = set(new_data.get("genres", []))
        merged_genres = list(existing_genres | new_genres)
        if merged_genres != list(existing_genres):
            update["$set"]["genres"] = merged_genres

        # Merge categories (union of existing and new)
        existing_categories = set(existing_game.get("categories", []))
        new_categories = set(new_data.get("categories", []))
        merged_categories = list(existing_categories | new_categories)
        if merged_categories != list(existing_categories):
            update["$set"]["categories"] = merged_categories

        # Merge best player counts
        existing_best = set(existing_game.get("best_player_count", []))
        new_best = set(new_data.get("best_player_count", []))
        merged_best = list(existing_best | new_best)
        if merged_best != list(existing_best):
            update["$set"]["best_player_count"] = merged_best

    # Clean up empty $set
    if not update["$set"]:
        del update["$set"]

    return update
