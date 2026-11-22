"""Boardgame persistence (F1-16).

Regression: inserts used ON CONFLICT (bgg_id) without the predicate of the
partial unique index ``boardgames_bgg_id_unique``, so every insert failed on
a database built from the migrations.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select


def _new_game(name: str, bgg_id: str | None):
    from app.repositories.models.boardgame_repo import NewBoardGameDb

    return NewBoardGameDb(
        id=uuid.uuid4(),
        canonical_name=name,
        bgg_id=bgg_id,
        created_at=datetime.now(timezone.utc),
    )


async def _count_games(**where) -> int:
    from app.db import get_db_session
    from app.orm_models.boardgame import BoardGameTable

    query = select(func.count()).select_from(BoardGameTable)
    for column, value in where.items():
        query = query.where(getattr(BoardGameTable, column) == value)
    async with get_db_session() as session:
        return (await session.execute(query)).scalar_one()


async def test_create_manual_boardgame_adds_it_to_library(client, make_user):
    user = await make_user()

    response = await client.post(
        "/api/boardgames/",
        json={"canonical_name": "Azul", "min_players": 2, "max_players": 4},
        headers=user.headers,
    )
    assert response.status_code == 200, response.text
    game = response.json()
    assert game["canonical_name"] == "Azul"
    assert game["bgg_id"] is None

    response = await client.get("/api/library/", headers=user.headers)
    assert response.status_code == 200
    assert [g["id"] for g in response.json()["games"]] == [game["id"]]


async def test_repository_create_returns_inserted_id():
    from app.repositories.postgresqldb.postgres_boardgames_repository import (
        PostgresBoardGameRepository,
    )

    game = _new_game("Wingspan", bgg_id="266192")

    stored_id = await PostgresBoardGameRepository().create(game)

    assert stored_id == game.id


async def test_repository_create_same_bgg_id_returns_existing_row():
    from app.repositories.postgresqldb.postgres_boardgames_repository import (
        PostgresBoardGameRepository,
    )

    repo = PostgresBoardGameRepository()
    first = _new_game("Brass: Birmingham", bgg_id="224517")
    second = _new_game("Brass Birmingham (duplicate import)", bgg_id="224517")

    first_id = await repo.create(first)
    second_id = await repo.create(second)

    assert second_id == first_id
    assert await _count_games(bgg_id="224517") == 1


async def test_repository_create_games_without_bgg_id_never_conflict():
    from app.repositories.postgresqldb.postgres_boardgames_repository import (
        PostgresBoardGameRepository,
    )

    repo = PostgresBoardGameRepository()

    await repo.create(_new_game("House game A", bgg_id=None))
    await repo.create(_new_game("House game B", bgg_id=None))

    assert await _count_games() == 2
