"""GET /gamesessions/available-games/{group_id} (F1-08).

Regressions:
- any authenticated user could list a group's libraries and member nicknames;
- a group without games returned `[]` instead of `{group_size, games}`, which
  crashed the session-creation page (it reads `response.data.games`).
"""
import uuid


async def _available(client, user, group_id: str, source: str = "group"):
    return await client.get(
        f"/api/gamesessions/available-games/{group_id}",
        params={"source": source},
        headers=user.headers,
    )


async def test_outsider_cannot_list_group_games(client, make_user, make_group, make_boardgame):
    admin = await make_user()
    outsider = await make_user()
    group = await make_group(admin)
    await make_boardgame(admin)

    response = await _available(client, outsider, group["id"])

    assert response.status_code == 403


async def test_unknown_group_returns_404(client, make_user):
    user = await make_user()

    response = await _available(client, user, str(uuid.uuid4()))

    assert response.status_code == 404


async def test_group_without_games_returns_empty_object(client, make_user, make_group):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)

    response = await _available(client, admin, group["id"])

    assert response.status_code == 200, response.text
    assert response.json() == {"group_size": 2, "games": []}


async def test_member_sees_group_games_with_owners(client, make_user, make_group, make_boardgame):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)
    admin_game = await make_boardgame(admin, min_players=2)
    member_game = await make_boardgame(member, min_players=3)

    response = await _available(client, member, group["id"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["group_size"] == 2
    games = {g["id"]: g for g in body["games"]}
    assert set(games) == {admin_game["id"], member_game["id"]}

    [owner] = games[admin_game["id"]]["owners"]
    assert owner == {
        "user_id": admin.id,
        "nickname": admin.nickname,
        "preferred_color": None,
        "is_me": False,
    }
    assert games[member_game["id"]]["owners"][0]["is_me"] is True
    # min_players 3 > group of 2
    assert games[member_game["id"]]["incompatible"] is True
    assert games[admin_game["id"]]["incompatible"] is False
    # compatible games are listed first
    assert body["games"][0]["id"] == admin_game["id"]


async def test_creator_source_lists_only_own_games(client, make_user, make_group, make_boardgame):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)
    await make_boardgame(admin)
    member_game = await make_boardgame(member)

    response = await _available(client, member, group["id"], source="creator")

    assert response.status_code == 200, response.text
    assert [g["id"] for g in response.json()["games"]] == [member_game["id"]]


async def test_editions_of_a_game_share_the_edition_group(client, make_user, make_group, make_boardgame):
    """F5-15: two editions (different years, so two games) get the same
    `edition_group`, which the session wizard uses to show them as one entry;
    a different game gets another one."""
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)
    first = await make_boardgame(admin, "Blood Rage", year_released=2015)
    second = await make_boardgame(member, "Blood Rage (Second Edition)", year_released=2022)
    other = await make_boardgame(admin, "Azul", year_released=2017)
    assert first["id"] != second["id"]

    response = await _available(client, admin, group["id"])

    assert response.status_code == 200, response.text
    games = {g["id"]: g for g in response.json()["games"]}
    assert games[first["id"]]["edition_group"] == games[second["id"]]["edition_group"] == "blood rage"
    assert games[other["id"]]["edition_group"] == "azul"
    # each edition keeps its own owners
    assert [o["is_me"] for o in games[first["id"]]["owners"]] == [True]
    assert [o["is_me"] for o in games[second["id"]]["owners"]] == [False]
