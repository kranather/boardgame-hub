"""GET /users/{user_id} — public profile (F1-04).

Regression: the endpoint returned the full profile (email, calendar_token,
Google calendar id...) of any user to any authenticated caller; with the
calendar_token anyone could read someone else's ICS feed.
"""
import uuid

PUBLIC_FIELDS = {"id", "nickname", "avatar_url", "preferred_color"}


async def _get_user(client, caller, user_id: str):
    return await client.get(f"/api/users/{user_id}", headers=caller.headers)


async def _with_calendar_token(client, user) -> str:
    response = await client.post("/api/users/me/calendar-token", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()["calendar_token"]


async def test_group_member_gets_only_public_fields(client, make_user, make_group):
    alice = await make_user()
    bob = await make_user()
    await make_group(alice, bob)
    token = await _with_calendar_token(client, bob)

    response = await _get_user(client, alice, bob.id)

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == PUBLIC_FIELDS
    assert body["id"] == bob.id
    assert body["nickname"] == bob.nickname
    assert token not in response.text
    assert bob.email not in response.text


async def test_user_outside_shared_groups_is_not_found(client, make_user, make_group):
    alice = await make_user()
    stranger = await make_user()
    await make_group(alice)
    await make_group(stranger)

    response = await _get_user(client, alice, stranger.id)

    assert response.status_code == 404


async def test_unknown_and_unrelated_users_look_the_same(client, make_user):
    alice = await make_user()
    stranger = await make_user()

    unrelated = await _get_user(client, alice, stranger.id)
    unknown = await _get_user(client, alice, str(uuid.uuid4()))

    assert unrelated.status_code == unknown.status_code == 404
    assert unrelated.json() == unknown.json()


async def test_removed_member_is_no_longer_visible(client, make_user, make_group):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)
    await client.delete(f"/api/playgroups/{group['id']}/members/{member.id}", headers=admin.headers)

    response = await _get_user(client, admin, member.id)

    assert response.status_code == 404


async def test_user_can_read_own_public_profile(client, make_user):
    alice = await make_user()

    response = await _get_user(client, alice, alice.id)

    assert response.status_code == 200
    assert set(response.json()) == PUBLIC_FIELDS


async def test_invalid_user_id_returns_422(client, make_user):
    alice = await make_user()

    response = await _get_user(client, alice, "not-a-uuid")

    assert response.status_code == 422


async def test_me_still_returns_full_profile(client, make_user):
    alice = await make_user()
    token = await _with_calendar_token(client, alice)

    response = await client.get("/api/auth/me", headers=alice.headers)

    assert response.status_code == 200
    assert response.json()["email"] == alice.email
    assert response.json()["calendar_token"] == token
