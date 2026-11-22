"""Sanity checks for the shared factories in conftest.py.

Later test modules rely on these factories: if one of these tests fails, fix
the factory (or the app regression it exposes) before anything else.
"""
import pytest


async def test_make_group_adds_members_via_invite(make_user, make_group):
    admin = await make_user()
    member = await make_user()

    group = await make_group(admin, member)

    roles = {m["user_id"]: m["role"] for m in group["members"]}
    assert roles == {admin.id: "admin", member.id: "member"}


@pytest.mark.xfail(
    strict=True,
    reason=(
        "F1-16: boardgame insert uses ON CONFLICT (bgg_id) but the migration "
        "creates a *partial* unique index, so every insert fails on a "
        "migrated database. Remove this marker when F1-16 is fixed."
    ),
)
async def test_make_session_invites_group_members(make_user, make_group, make_session):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)

    session = await make_session(admin, group)

    assert session["status"] == "proposed"
    statuses = {p["user_id"]: p["status"] for p in session["participants"]}
    assert statuses == {admin.id: "accepted", member.id: "pending"}


async def test_database_is_clean_between_tests(client, make_user):
    # Other tests create groups: a fresh user must see none of them, and the
    # fixed nickname would collide on re-runs against TEST_DATABASE_URL
    # without per-test truncation.
    user = await make_user(nickname="isolationcheck")

    response = await client.get("/api/playgroups/", headers=user.headers)

    assert response.status_code == 200
    assert response.json() == []
