# ==================== DEDUPLICATION HELPERS ====================
import re
from typing import Any
import unicodedata

from app.helpers.helper_service import now_iso
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.models.boardgame_repo import (
    BoardGameDb,
    MetadataSourceDb,
    MetadataSourceType,
    UpdateBoardGameDb,
)


def normalize_game_name(name: str) -> str:
    """Normalize game name for deduplication matching.

    Stored in boardgames.normalized_name (F4-05): if you change it, add a
    migration that recomputes the column, or old games stop matching."""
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
    name: str,
    bgg_id: str | None = None,
    year_released: int | None = None,
    *,
    boardgames_repo: BoardgamesRepository,
) -> BoardGameDb | None:
    """Find the existing record of the same game, or None.

    Rules (F1-11):
    1. Same `bgg_id` → same game.
    2. Otherwise match on the normalized name, but:
       - when importing from BGG (`bgg_id` given) only games *without* a
         bgg_id are candidates: a game with another bgg_id is a different
         game (e.g. "Dune" 1979 vs "Dune" 2019, or two editions);
       - when both years are known and differ, it is a different game;
       - if several games still match, the name is ambiguous and nothing is
         merged (better a duplicate than merging two different games).

    Name matching covers every game in the catalogue, through the indexed
    column boardgames.normalized_name (F4-05). If this function changes, that
    column must be recomputed with a migration.
    """
    if bgg_id:
        existing = await boardgames_repo.get_by_bgg_id(bgg_id=bgg_id)
        if existing:
            return existing

    # one indexed query on boardgames.normalized_name (F4-05)
    candidates = await boardgames_repo.find_by_normalized_name(normalize_game_name(name))
    if bgg_id:
        candidates = [c for c in candidates if c.bgg_id is None]
    if year_released is not None:
        candidates = [c for c in candidates if c.year_released in (None, year_released)]

    if len(candidates) != 1:
        return None
    return await boardgames_repo.get_by_id(candidates[0].id)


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
    # Replace the entry for this source (if any) and keep every other source.
    # Assign a new list: mutating the default (`update.metadata_sources.append`)
    # does not mark the field as set, so the repository silently skipped it
    # and the new source was never persisted (F1-10).
    update.metadata_sources = [
        s for s in existing_game.metadata_sources if s.source != new_source
    ] + [new_metadata]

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
            "thumbnail_url",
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
