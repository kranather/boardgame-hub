"""Metadata source merging (F1-10).

Regression: adding a *new* metadata source to an existing game (e.g. a BGG
import of a game first created manually, or a manual entry of a game that
came from BGG) appended to the default list of UpdateBoardGameDb without
marking the field as set, so the repository ignored it and the source was
never stored.
"""
import uuid
from datetime import datetime, timezone


def _sources(game: dict) -> dict[str, dict]:
    return {s["source"]: s for s in game["metadata_sources"]}


async def _get_game(client, user, game_id: str) -> dict:
    response = await client.get(f"/api/boardgames/{game_id}", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


async def test_bgg_import_adds_source_to_manual_game(client, make_user, make_boardgame):
    from app.api.bgg_router import _upsert_game
    from app.models.bgg import BggGameData
    from app.repositories.postgresqldb.postgres_boardgames_repository import (
        PostgresBoardGameRepository,
    )

    user = await make_user()
    manual = await make_boardgame(user, name="Terraforming Mars", min_players=1, description=None)

    game_id = await _upsert_game(
        BggGameData(
            bgg_id="167791",
            canonical_name="Terraforming Mars",
            min_players=1,
            max_players=5,
            description="Compete to make Mars habitable.",
        ),
        PostgresBoardGameRepository(),
    )

    assert str(game_id) == manual["id"]
    game = await _get_game(client, user, manual["id"])
    assert set(_sources(game)) == {"manual", "boardgamegeek"}
    assert game["bgg_id"] == "167791"
    # BGG only fills fields that were empty
    assert game["description"] == "Compete to make Mars habitable."
    assert game["max_players"] == 4  # set manually by make_boardgame, kept


async def test_manual_entry_adds_source_to_existing_game(client, make_user, make_boardgame):
    owner = await make_user()
    other = await make_user()
    game = await make_boardgame(owner, name="Cascadia")
    # Simulate a game that came from BGG only
    from app.repositories.models.boardgame_repo import (
        MetadataSourceDb, MetadataSourceType, UpdateBoardGameDb,
    )
    from app.repositories.postgresqldb.postgres_boardgames_repository import (
        PostgresBoardGameRepository,
    )
    await PostgresBoardGameRepository().update(
        uuid.UUID(game["id"]),
        UpdateBoardGameDb(metadata_sources=[MetadataSourceDb(
            source=MetadataSourceType.BOARDGAMEGEEK, data={"bgg_id": "314343"},
            last_updated=datetime.now(timezone.utc),
        )]),
    )

    response = await client.post(
        "/api/boardgames/", json={"canonical_name": "Cascadia"}, headers=other.headers
    )

    assert response.status_code == 200, response.text
    assert response.json()["id"] == game["id"]
    assert set(_sources(await _get_game(client, owner, game["id"]))) == {"boardgamegeek", "manual"}


async def test_same_source_is_replaced_not_duplicated(client, make_user, make_boardgame):
    owner = await make_user()
    other = await make_user()
    game = await make_boardgame(owner, name="Ark Nova")

    response = await client.post(
        "/api/boardgames/",
        json={"canonical_name": "Ark Nova", "playing_time": 150},
        headers=other.headers,
    )

    assert response.status_code == 200, response.text
    sources = (await _get_game(client, owner, game["id"]))["metadata_sources"]
    assert [s["source"] for s in sources] == ["manual"]
    assert sources[0]["data"]["playing_time"] == 150


async def test_merge_does_not_mutate_the_input_game():
    from app.helpers.helper_game_service import merge_game_metadata
    from app.repositories.models.boardgame_repo import (
        BoardGameDb, MetadataSourceDb, MetadataSourceType,
    )

    original = MetadataSourceDb(
        source=MetadataSourceType.MANUAL, data={"a": 1}, last_updated=datetime.now(timezone.utc)
    )
    game = BoardGameDb(
        id=uuid.uuid4(), canonical_name="X", metadata_sources=[original],
        created_at=datetime.now(timezone.utc),
    )

    update = await merge_game_metadata(game, MetadataSourceType.MANUAL, {"a": 2})

    assert game.metadata_sources == [original]
    assert "metadata_sources" in update.model_fields_set
    assert [s.data for s in update.metadata_sources] == [{"a": 2}]
