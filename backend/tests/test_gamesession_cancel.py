"""PATCH /gamesessions/{id}/cancel (F1-05).

Regression: the cancellation notification was created with the canceller's
user_id, so the canceller received N-1 copies and the participants none.
"""


async def _cancel(client, user, session_id: str):
    return await client.patch(f"/api/gamesessions/{session_id}/cancel", headers=user.headers)


async def _respond(client, user, session_id: str, status: str):
    response = await client.post(
        f"/api/gamesessions/{session_id}/respond", json={"status": status}, headers=user.headers
    )
    assert response.status_code == 200, response.text


async def _cancel_notifications(client, user) -> list[dict]:
    response = await client.get("/api/notifications/", headers=user.headers)
    assert response.status_code == 200, response.text
    return [n for n in response.json() if n["notification_type"] == "session_cancelled"]


async def test_participants_are_notified_not_the_canceller(
    client, make_user, make_group, make_session
):
    creator = await make_user()
    alice = await make_user()
    bob = await make_user()
    group = await make_group(creator, alice, bob, name="Friday Night")
    session = await make_session(creator, group)

    response = await _cancel(client, creator, session["id"])

    assert response.status_code == 200, response.text
    assert await _cancel_notifications(client, creator) == []
    for participant in (alice, bob):
        [notification] = await _cancel_notifications(client, participant)
        assert notification["data"]["session_id"] == session["id"]
        assert notification["data"]["group_id"] == group["id"]
        assert "Friday Night" in notification["message"]


async def test_declined_participants_are_not_notified(
    client, make_user, make_group, make_session
):
    creator = await make_user()
    accepted = await make_user()
    declined = await make_user()
    group = await make_group(creator, accepted, declined)
    session = await make_session(creator, group)
    await _respond(client, accepted, session["id"], "accepted")
    await _respond(client, declined, session["id"], "declined")

    await _cancel(client, creator, session["id"])

    assert len(await _cancel_notifications(client, accepted)) == 1
    assert await _cancel_notifications(client, declined) == []


async def test_admin_cancelling_someone_elses_session_notifies_the_creator(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    creator = await make_user()
    group = await make_group(admin, creator)
    session = await make_session(creator, group)
    await _respond(client, admin, session["id"], "accepted")

    response = await _cancel(client, admin, session["id"])

    assert response.status_code == 200, response.text
    assert len(await _cancel_notifications(client, creator)) == 1
    assert await _cancel_notifications(client, admin) == []
