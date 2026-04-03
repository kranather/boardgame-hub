# ==================== DEDUPLICATION HELPERS ====================
import re
from typing import Any
import unicodedata

from app.helpers.helper_service import generate_uuid, now_iso
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.models.boardgame_repo import (
    BoardGameDb,
    MetadataSourceDb,
    MetadataSourceType,
    UpdateBoardGameDb,
)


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
    name: str, bgg_id: str | None = None, boardgames_repo=BoardgamesRepository
) -> BoardGameDb | None:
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
        if normalize_game_name(game.canonical_name) == normalized_name:
            return game

    return None


async def merge_game_metadata(
    existing_game: BoardGameDb,
    new_source: MetadataSourceType,
    new_data: dict[str, Any],
    bgg_id: str | None = None,
) -> UpdateBoardGameDb:
    """Merge new metadata into existing game, preserving manual data priority."""
    # update = {"$set": {}}
    update = UpdateBoardGameDb() 
    # Add new metadata source
    new_metadata = MetadataSourceDb(
        source=new_source, data=new_data, last_updated=now_iso()
    )
    # Check if source already exists
    existing_sources = existing_game.metadata_sources
    source_exists = any(s.source == new_source for s in existing_sources)

    if source_exists:
        # Update existing source
        for i, source in enumerate(existing_sources):
            if source.source == new_source:
                existing_sources[i] = new_metadata
                break
        update.metadata_sources = existing_sources
    else:
        # Add new source
        update.metadata_sources.append(new_metadata)

    # Update BGG ID if provided and not already set
    if bgg_id and not existing_game.bgg_id:
        update.bgg_id = bgg_id

    # For fields from BGG, only update if current value is None (manual data takes priority)
    if new_source == MetadataSourceType.BOARDGAMEGEEK:
        for field in [
            "min_players",
            "max_players",
            "playing_time",
            "weight",
            "image_url",
            "description",
            "year_released",
        ]:
            if getattr(existing_game,field) is None and new_data.get(field) is not None:
                setattr(update, field, new_data.get(field))

        # average_rating: always update from BGG (it changes over time)
        if new_data.get("average_rating") is not None:
            update.average_rating = new_data.get("average_rating")

        # Merge genres (union of existing and new)
        existing_genres = set(existing_game.genres)
        new_genres:set[str] = set(new_data.get("genres", []))
        merged_genres = list(existing_genres | new_genres)
        if merged_genres != list(existing_genres):
            update.genres = merged_genres

        # Merge categories (union of existing and new)
        existing_categories = set(existing_game.categories)
        new_categories: set[str] = set(new_data.get("categories", []))
        merged_categories = list(existing_categories | new_categories)
        if merged_categories != list(existing_categories):
            update.categories = merged_categories

        # Always take player_count from BGG as source of truth
        new_pc = new_data.get("player_count")
        if new_pc:
            update.player_count = new_pc

        # Always take subtype and parent_bgg_id from BGG as source of truth
        new_subtype = new_data.get("subtype")
        if new_subtype:
            update.subtype = new_subtype

        new_parent = new_data.get("parent_bgg_id")
        if new_parent:
            update.parent_bgg_id = new_parent

    return update
