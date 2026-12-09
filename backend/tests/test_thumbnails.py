"""The BGG thumbnail of a game (GH-12).

image_url is the original image uploaded to BGG (hundreds of KB): the library
grid downloaded it for every card. The <thumbnail> is now stored too, also
for the games imported before, at their next BGG import.
"""
import xml.etree.ElementTree as ET

from app.api.bgg_router import _parse_bgg_thing, _upsert_game
from app.models.bgg import BggGameData
from app.repositories.postgresqldb.postgres_boardgames_repository import (
    PostgresBoardGameRepository,
)

THUMB = "https://cf.geekdo-images.com/x__thumb/img/a=/fit-in/200x150/pic1.jpg"
IMAGE = "https://cf.geekdo-images.com/x__original/img/b=/0x0/pic1.jpg"
THING = (
    '<item type="boardgame" id="13"><thumbnail>' + THUMB + '</thumbnail>'
    '<image>' + IMAGE + '</image><name type="primary" value="Catan"/></item>'
)


def test_the_bgg_thumbnail_is_read():
    data = _parse_bgg_thing(ET.fromstring(THING), "13")

    assert data.thumbnail_url == THUMB
    assert data.image_url == IMAGE


async def test_the_library_returns_the_thumbnail(client, make_user):
    from app.repositories.postgresqldb.postgres_user_libraries_repository import (
        PostgresUserLibrariesRepository,
    )
    import uuid

    user = await make_user()
    game_id = await _upsert_game(
        _parse_bgg_thing(ET.fromstring(THING), "13"), PostgresBoardGameRepository()
    )
    await PostgresUserLibrariesRepository().add_boardgame(uuid.UUID(user.id), game_id)

    response = await client.get("/api/library/", headers=user.headers)

    assert response.status_code == 200, response.text
    [game] = response.json()["games"]
    assert (game["thumbnail_url"], game["image_url"]) == (THUMB, IMAGE)


async def test_a_game_imported_before_gets_its_thumbnail_at_the_next_import():
    repo = PostgresBoardGameRepository()
    old = await _upsert_game(
        BggGameData(bgg_id="13", canonical_name="Catan", image_url=IMAGE), repo
    )
    assert (await repo.get_by_id(old)).thumbnail_url is None

    again = await _upsert_game(_parse_bgg_thing(ET.fromstring(THING), "13"), repo)

    game = await repo.get_by_id(again)
    assert again == old
    assert (game.thumbnail_url, game.image_url) == (THUMB, IMAGE)
