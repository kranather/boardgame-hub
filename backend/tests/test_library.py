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
