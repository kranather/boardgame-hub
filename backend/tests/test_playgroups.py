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


# ---------------------------------------------------------------------------
# POST /playgroups/{group_id}/invite-response  (F1-02)
# ---------------------------------------------------------------------------

async def _direct_invite(client, admin, group_id: str, invitee) -> dict:
    """Admin invites `invitee` by nickname; returns the invitee's notification."""
    response = await client.post(
        f"/api/playgroups/{group_id}/direct-invite",
        json={"identifier": invitee.nickname},
        headers=admin.headers,
    )
    assert response.status_code == 200, response.text

    response = await client.get("/api/notifications/", headers=invitee.headers)
    assert response.status_code == 200, response.text
    invites = [
        n for n in response.json()
        if n["notification_type"] == "group_invite" and n["data"]["group_id"] == group_id
    ]
    assert len(invites) == 1, response.json()
    return invites[0]


async def _respond(client, user, group_id: str, notification_id: str, accepted: bool):
    return await client.post(
        f"/api/playgroups/{group_id}/invite-response",
        json={"notification_id": notification_id, "accepted": accepted},
        headers=user.headers,
    )


async def _notifications_of_type(client, user, notification_type: str) -> list[dict]:
    response = await client.get("/api/notifications/", headers=user.headers)
    assert response.status_code == 200, response.text
    return [n for n in response.json() if n["notification_type"] == notification_type]


async def test_invited_user_can_accept(client, make_user, make_group):
    admin = await make_user()
    invitee = await make_user()
    group = await make_group(admin)
    invite = await _direct_invite(client, admin, group["id"], invitee)

    response = await _respond(client, invitee, group["id"], invite["id"], accepted=True)

    assert response.status_code == 200, response.text
    assert invitee.id in _member_ids(await _get_group(client, group["id"], admin))
    [answered] = await _notifications_of_type(client, invitee, "group_invite")
    assert answered["read"] is True
    assert answered["data"]["invite_response"] == "accepted"


async def test_declined_invite_does_not_add_member(client, make_user, make_group):
    admin = await make_user()
    invitee = await make_user()
    group = await make_group(admin)
    invite = await _direct_invite(client, admin, group["id"], invitee)

    response = await _respond(client, invitee, group["id"], invite["id"], accepted=False)

    assert response.status_code == 200, response.text
    assert _member_ids(await _get_group(client, group["id"], admin)) == {admin.id}


async def test_user_without_invite_cannot_join(client, make_user, make_group):
    """Regression: any authenticated user could join any group by id."""
    admin = await make_user()
    intruder = await make_user()
    group = await make_group(admin)

    response = await _respond(client, intruder, group["id"], str(uuid.uuid4()), accepted=True)

    assert response.status_code == 404
    assert _member_ids(await _get_group(client, group["id"], admin)) == {admin.id}


async def test_removed_member_cannot_rejoin_with_old_invite(client, make_user, make_group):
    """Regression: an ex-member knew the group id and could rejoin at will."""
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin)
    invite = await _direct_invite(client, admin, group["id"], member)
    assert (await _respond(client, member, group["id"], invite["id"], True)).status_code == 200
    await client.delete(f"/api/playgroups/{group['id']}/members/{member.id}", headers=admin.headers)

    response = await _respond(client, member, group["id"], invite["id"], accepted=True)

    assert response.status_code == 409
    assert member.id not in _member_ids(await _get_group(client, group["id"], admin))


async def test_someone_elses_invite_cannot_be_used(client, make_user, make_group):
    admin = await make_user()
    invitee = await make_user()
    intruder = await make_user()
    group = await make_group(admin)
    invite = await _direct_invite(client, admin, group["id"], invitee)

    response = await _respond(client, intruder, group["id"], invite["id"], accepted=True)

    assert response.status_code == 404
    assert intruder.id not in _member_ids(await _get_group(client, group["id"], admin))


async def test_invite_for_another_group_cannot_be_used(client, make_user, make_group):
    admin = await make_user()
    invitee = await make_user()
    invited_group = await make_group(admin, name="Invited")
    other_group = await make_group(admin, name="Other")
    invite = await _direct_invite(client, admin, invited_group["id"], invitee)

    response = await _respond(client, invitee, other_group["id"], invite["id"], accepted=True)

    assert response.status_code == 404
    assert invitee.id not in _member_ids(await _get_group(client, other_group["id"], admin))


async def test_invite_response_notifies_only_the_inviter(client, make_user, make_group):
    inviter = await make_user()
    other_admin = await make_user()
    invitee = await make_user()
    group = await make_group(inviter, other_admin)
    await client.patch(
        f"/api/playgroups/{group['id']}/members/{other_admin.id}/promote",
        headers=inviter.headers,
    )
    invite = await _direct_invite(client, inviter, group["id"], invitee)

    await _respond(client, invitee, group["id"], invite["id"], accepted=True)

    assert len(await _notifications_of_type(client, inviter, "group_invite_response")) == 1
    assert await _notifications_of_type(client, other_admin, "group_invite_response") == []


async def test_invite_response_rejects_malformed_notification_id(client, make_user, make_group):
    admin = await make_user()
    group = await make_group(admin)

    response = await _respond(client, admin, group["id"], "not-a-uuid", accepted=True)

    assert response.status_code == 422
