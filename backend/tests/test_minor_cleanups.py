"""Small fixes (F4-13)."""
import uuid
from datetime import datetime, timezone

from app.helpers.helper_service import now_iso
from app.repositories.models.boardgame_repo import BoardGameDb
from app.repositories.models.playgroup_repo import PlayGroupInvitationDb
from app.repositories.postgresqldb.postgres_playgroups_repository import (
    PostgresPlaygroupRepository,
)


# --- "%" and "_" in a search are letters ----------------------------------------------------

async def test_search_treats_percent_and_underscore_as_letters(client, make_user, make_boardgame):
    user = await make_user()
    await make_boardgame(user, "100% Fun")
    await make_boardgame(user, "Ab_cd")
    await make_boardgame(user, "Abxcd")
    await make_boardgame(user, "Fun 100")

    async def search(text):
        response = await client.get("/api/boardgames/", params={"search": text}, headers=user.headers)
        assert response.status_code == 200, response.text
        return sorted(g["canonical_name"] for g in response.json())

    assert await search("b_c") == ["Ab_cd"]  # "_" is not "any one letter"
    assert await search("%") == ["100% Fun"]  # "%" is not "anything"
    assert await search("100%") == ["100% Fun"]
    assert await search("ab") == ["Ab_cd", "Abxcd"]  # the plain search still works, any case
    assert await search("\\") == []  # a backslash is not an error


# --- sessions come newest first -----------------------------------------------------------

async def test_sessions_are_listed_newest_first(client, make_user, make_group, make_session):
    admin = await make_user()
    group = await make_group(admin)
    created = [(await make_session(admin, group))["id"] for _ in range(3)]

    response = await client.get("/api/gamesessions/", headers=admin.headers)

    assert [s["id"] for s in response.json()] == list(reversed(created))


# --- the same invite code in two groups ---------------------------------------------------

async def test_a_duplicate_invite_code_does_not_break_joining(client, make_user, make_group):
    admin = await make_user()
    first = await make_group(admin)
    second = await make_group(admin)
    repo = PostgresPlaygroupRepository()
    for group in (first, second):
        await repo.add_invitation(
            uuid.UUID(group["id"]),
            PlayGroupInvitationDb(
                id=uuid.uuid4(), code="SAMECODE", created_by=uuid.UUID(admin.id),
                created_at=datetime.now(timezone.utc), used=False,
            ),
        )

    found = await repo.get_by_invite_code("SAMECODE")

    assert found is not None and str(found.id) == first["id"]  # the older one
    friend = await make_user()
    joined = await client.post("/api/playgroups/join/SAMECODE", headers=friend.headers)
    assert joined.status_code == 200, joined.text


# --- NULL genres and categories ------------------------------------------------------------

def test_a_game_with_null_genres_and_categories_is_readable():
    game = BoardGameDb.model_validate(
        {
            "id": uuid.uuid4(), "canonical_name": "Old row", "genres": None,
            "categories": None, "created_at": now_iso(),
        }
    )
    assert game.genres == [] and game.categories == []
