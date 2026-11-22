"""PlayGroup membership management."""
import uuid


def _member_ids(group: dict) -> set[str]:
    return {m["user_id"] for m in group["members"]}


async def _get_group(client, group_id: str, user) -> dict:
    response = await client.get(f"/api/playgroups/{group_id}", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


# ---------------------------------------------------------------------------
# DELETE /playgroups/{group_id}/members/{user_id}  (F1-01)
# ---------------------------------------------------------------------------

async def test_admin_removes_target_member_not_themselves(client, make_user, make_group):
    admin = await make_user()
    alice = await make_user()
    bob = await make_user()
    group = await make_group(admin, alice, bob)

    response = await client.delete(
        f"/api/playgroups/{group['id']}/members/{alice.id}", headers=admin.headers
    )

    assert response.status_code == 200, response.text
    assert _member_ids(await _get_group(client, group["id"], admin)) == {admin.id, bob.id}


async def test_removed_member_loses_access(client, make_user, make_group):
    admin = await make_user()
    alice = await make_user()
    group = await make_group(admin, alice)

    await client.delete(f"/api/playgroups/{group['id']}/members/{alice.id}", headers=admin.headers)

    response = await client.get(f"/api/playgroups/{group['id']}", headers=alice.headers)
    assert response.status_code == 403


async def test_admin_cannot_remove_themselves(client, make_user, make_group):
    admin = await make_user()
    alice = await make_user()
    group = await make_group(admin, alice)

    response = await client.delete(
        f"/api/playgroups/{group['id']}/members/{admin.id}", headers=admin.headers
    )

    assert response.status_code == 400
    assert _member_ids(await _get_group(client, group["id"], admin)) == {admin.id, alice.id}


async def test_non_admin_cannot_remove_members(client, make_user, make_group):
    admin = await make_user()
    alice = await make_user()
    bob = await make_user()
    group = await make_group(admin, alice, bob)

    response = await client.delete(
        f"/api/playgroups/{group['id']}/members/{bob.id}", headers=alice.headers
    )

    assert response.status_code == 403
    assert _member_ids(await _get_group(client, group["id"], admin)) == {admin.id, alice.id, bob.id}


async def test_remove_non_member_returns_404(client, make_user, make_group):
    admin = await make_user()
    outsider = await make_user()
    group = await make_group(admin)

    response = await client.delete(
        f"/api/playgroups/{group['id']}/members/{outsider.id}", headers=admin.headers
    )

    assert response.status_code == 404


async def test_remove_member_with_invalid_ids_returns_422(client, make_user, make_group):
    admin = await make_user()
    group = await make_group(admin)

    response = await client.delete(
        f"/api/playgroups/{group['id']}/members/not-a-uuid", headers=admin.headers
    )
    assert response.status_code == 422

    response = await client.delete(
        f"/api/playgroups/not-a-uuid/members/{uuid.uuid4()}", headers=admin.headers
    )
    assert response.status_code == 422
