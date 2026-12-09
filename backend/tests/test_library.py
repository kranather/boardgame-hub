"""User library (F1-07).

Regression: PATCH /library/{game_id}/visibility used the game id as the user
id, so the library lookup never matched and the endpoint always failed.
"""
import uuid


async def _library(client, user) -> dict[str, dict]:
    response = await client.get("/api/library/", headers=user.headers)
    assert response.status_code == 200, response.text
    return {g["id"]: g for g in response.json()["games"]}


async def _set_visibility(client, user, game_id: str, visible: bool):
    return await client.patch(
        f"/api/library/{game_id}/visibility",
        params={"visible": str(visible).lower()},
        headers=user.headers,
    )


async def test_library_exposes_visibility_defaulting_to_true(client, make_user, make_boardgame):
    user = await make_user()
    game = await make_boardgame(user)

    library = await _library(client, user)

    assert library[game["id"]]["is_visible"] is True


async def test_hide_and_show_game(client, make_user, make_boardgame):
    user = await make_user()
    game = await make_boardgame(user)

    response = await _set_visibility(client, user, game["id"], False)
    assert response.status_code == 200, response.text
    assert (await _library(client, user))[game["id"]]["is_visible"] is False

    response = await _set_visibility(client, user, game["id"], True)
    assert response.status_code == 200, response.text
    assert (await _library(client, user))[game["id"]]["is_visible"] is True


async def test_visibility_change_only_affects_own_library(client, make_user, make_boardgame):
    owner = await make_user()
    other = await make_user()
    game = await make_boardgame(owner)
    response = await client.post(f"/api/library/{game['id']}", headers=other.headers)
    assert response.status_code == 200, response.text

    await _set_visibility(client, owner, game["id"], False)

    assert (await _library(client, owner))[game["id"]]["is_visible"] is False
    assert (await _library(client, other))[game["id"]]["is_visible"] is True


async def test_game_not_in_library_returns_404(client, make_user, make_boardgame):
    owner = await make_user()
    other = await make_user()
    game = await make_boardgame(owner)

    assert (await _set_visibility(client, other, game["id"], False)).status_code == 404
    assert (await _set_visibility(client, other, str(uuid.uuid4()), False)).status_code == 404


async def test_malformed_game_id_returns_422(client, make_user):
    user = await make_user()

    assert (await _set_visibility(client, user, "not-a-uuid", False)).status_code == 422


async def test_hidden_game_is_not_offered_for_sessions(client, make_user, make_group, make_boardgame):
    admin = await make_user()
    group = await make_group(admin)
    shown = await make_boardgame(admin)
    hidden = await make_boardgame(admin)
    await _set_visibility(client, admin, hidden["id"], False)

    response = await client.get(
        f"/api/gamesessions/available-games/{group['id']}", headers=admin.headers
    )

    assert response.status_code == 200, response.text
    offered = {g["id"] for g in response.json()["games"]}
    assert shown["id"] in offered
    assert hidden["id"] not in offered


# ---------------------------------------------------------------------------
# Clear the whole library (GH-9)
# ---------------------------------------------------------------------------

async def _clear(client, user):
    return await client.delete("/api/library/", headers=user.headers)


async def test_clear_removes_every_game_hidden_ones_too(client, make_user, make_boardgame):
    user = await make_user()
    games = [await make_boardgame(user) for _ in range(3)]
    await _set_visibility(client, user, games[0]["id"], False)

    response = await _clear(client, user)

    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": 3}
    assert await _library(client, user) == {}


async def test_clear_keeps_the_catalogue_and_the_other_libraries(client, make_user, make_boardgame):
    user = await make_user()
    other = await make_user()
    mine = await make_boardgame(user)
    theirs = await make_boardgame(other)

    assert (await _clear(client, user)).status_code == 200

    response = await client.get(f"/api/boardgames/{mine['id']}", headers=user.headers)
    assert response.status_code == 200, response.text
    assert list(await _library(client, other)) == [theirs["id"]]


async def test_clear_keeps_the_game_of_an_existing_session(client, make_user, make_group, make_session):
    user = await make_user()
    group = await make_group(user)
    session = await make_session(user, group)

    assert (await _clear(client, user)).status_code == 200

    response = await client.get(f"/api/gamesessions/{session['id']}", headers=user.headers)
    assert response.status_code == 200, response.text
    assert response.json()["fixed_boardgame_id"] == session["fixed_boardgame_id"]


async def test_clear_without_a_library_removes_nothing(client, make_user):
    user = await make_user()

    response = await _clear(client, user)

    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": 0}


async def test_clear_is_refused_while_an_import_is_running(client, make_user, make_boardgame):
    from app.repositories.postgresqldb.postgres_import_job_repository import (
        PostgresImportJobRepository,
    )

    user = await make_user()
    game = await make_boardgame(user)
    await PostgresImportJobRepository().start(uuid.UUID(user.id))

    response = await _clear(client, user)

    assert response.status_code == 409, response.text
    assert list(await _library(client, user)) == [game["id"]]


async def test_clear_is_allowed_after_the_import_has_finished(client, make_user, make_boardgame):
    from app.repositories.models.import_job_repo import ImportJobProgress
    from app.repositories.postgresqldb.postgres_import_job_repository import (
        PostgresImportJobRepository,
    )

    user = await make_user()
    await make_boardgame(user)
    repo = PostgresImportJobRepository()
    await repo.start(uuid.UUID(user.id))
    await repo.update(uuid.UUID(user.id), ImportJobProgress(status="done"))

    response = await _clear(client, user)

    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": 1}
