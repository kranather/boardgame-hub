"""Boardgame deduplication (F1-11).

Regressions:
- games with different BGG ids but the same normalized name were merged
  (e.g. "Dune" 1979 and "Dune" 2019, or two editions);
- only the first 1000 games were scanned, silently disabling dedup beyond.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, text


async def _import_bgg(bgg_id: str, name: str, year: int | None = None) -> uuid.UUID:
    from app.api.bgg_router import _upsert_game
    from app.models.bgg import BggGameData
    from app.repositories.postgresqldb.postgres_boardgames_repository import (
        PostgresBoardGameRepository,
    )

    return await _upsert_game(
        BggGameData(bgg_id=bgg_id, canonical_name=name, year_released=year),
        PostgresBoardGameRepository(),
    )


async def _count_games() -> int:
    from app.db import get_db_session
    from app.orm_models.boardgame import BoardGameTable

    async with get_db_session() as session:
        return (await session.execute(select(func.count()).select_from(BoardGameTable))).scalar_one()


async def _create_manual(client, user, name: str, **fields) -> dict:
    response = await client.post(
        "/api/boardgames/", json={"canonical_name": name, **fields}, headers=user.headers
    )
    assert response.status_code == 200, response.text
    return response.json()


async def test_same_name_different_bgg_ids_are_different_games():
    dune_1979 = await _import_bgg("121", "Dune", 1979)
    dune_2019 = await _import_bgg("283355", "Dune", 2019)

    assert dune_1979 != dune_2019
    assert await _count_games() == 2


async def test_editions_with_different_bgg_ids_are_not_merged():
    first = await _import_bgg("31260", "Agricola")
    revised = await _import_bgg("200680", "Agricola (Revised Edition)")

    assert first != revised


async def test_bgg_import_links_the_single_matching_manual_game(client, make_user):
    user = await make_user()
    manual = await _create_manual(client, user, "Spirit Island", year_released=2017)

    game_id = await _import_bgg("162886", "Spirit Island", 2017)

    assert str(game_id) == manual["id"]
    assert await _count_games() == 1


async def test_bgg_import_does_not_link_manual_game_with_other_year(client, make_user):
    user = await make_user()
    manual = await _create_manual(client, user, "Dune", year_released=1979)

    game_id = await _import_bgg("283355", "Dune", 2019)

    assert str(game_id) != manual["id"]
    assert await _count_games() == 2


async def test_ambiguous_manual_entry_creates_a_new_game(client, make_user):
    await _import_bgg("121", "Dune", 1979)
    await _import_bgg("283355", "Dune", 2019)
    user = await make_user()

    game = await _create_manual(client, user, "Dune")

    assert game["bgg_id"] is None
    assert await _count_games() == 3


async def test_manual_entry_with_year_picks_the_right_edition(client, make_user):
    await _import_bgg("121", "Dune", 1979)
    dune_2019 = await _import_bgg("283355", "Dune", 2019)
    user = await make_user()

    game = await _create_manual(client, user, "Dune", year_released=2019)

    assert game["id"] == str(dune_2019)
    assert await _count_games() == 2


async def test_dedup_works_beyond_the_first_1000_games(client, make_user):
    from app.db import engine

    now = datetime.now(timezone.utc)
    rows = [
        {"id": uuid.uuid4(), "name": f"Filler game {i:04d}", "now": now}
        for i in range(1000)
    ]
    rows.append({"id": uuid.uuid4(), "name": "Twilight Imperium", "now": now})
    target_id = rows[-1]["id"]
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO boardgames (id, canonical_name, normalized_name, genres, categories, "
                "metadata_sources, created_at) "
                "VALUES (:id, :name, lower(:name), '{}', '{}', '[]'::jsonb, :now)"
            ),
            rows,
        )
    user = await make_user()

    game = await _create_manual(client, user, "Twilight Imperium")

    assert game["id"] == str(target_id)
    assert await _count_games() == 1001
