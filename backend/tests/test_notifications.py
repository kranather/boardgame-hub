"""Notification endpoints (F1-06).

Regression: PATCH /notifications/{id}/read read `result.matched_count`
(MongoDB leftover) on a repository returning None, so it always failed with
a 500 and the frontend silently kept the notification unread.
"""
import uuid


async def _notifications(client, user, unread_only: bool = False) -> list[dict]:
    response = await client.get(
        "/api/notifications/",
        params={"unread_only": str(unread_only).lower()},
        headers=user.headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _user_with_notifications(make_user, make_group, make_session, count: int = 1):
    """Return (creator, invitee): `invitee` gets one session invite per session."""
    creator = await make_user()
    invitee = await make_user()
    group = await make_group(creator, invitee)
    for _ in range(count):
        await make_session(creator, group)
    return creator, invitee


async def test_mark_single_notification_read(client, make_user, make_group, make_session):
    _, invitee = await _user_with_notifications(make_user, make_group, make_session, count=2)
    first, second = await _notifications(client, invitee, unread_only=True)

    response = await client.patch(f"/api/notifications/{first['id']}/read", headers=invitee.headers)

    assert response.status_code == 200, response.text
    assert [n["id"] for n in await _notifications(client, invitee, unread_only=True)] == [second["id"]]


async def test_mark_read_is_idempotent(client, make_user, make_group, make_session):
    _, invitee = await _user_with_notifications(make_user, make_group, make_session)
    [notification] = await _notifications(client, invitee)
    url = f"/api/notifications/{notification['id']}/read"

    assert (await client.patch(url, headers=invitee.headers)).status_code == 200
    assert (await client.patch(url, headers=invitee.headers)).status_code == 200


async def test_cannot_mark_someone_elses_notification(client, make_user, make_group, make_session):
    creator, invitee = await _user_with_notifications(make_user, make_group, make_session)
    [notification] = await _notifications(client, invitee)

    response = await client.patch(f"/api/notifications/{notification['id']}/read", headers=creator.headers)

    assert response.status_code == 404
    [still_unread] = await _notifications(client, invitee, unread_only=True)
    assert still_unread["id"] == notification["id"]


async def test_unknown_notification_returns_404(client, make_user):
    user = await make_user()

    response = await client.patch(f"/api/notifications/{uuid.uuid4()}/read", headers=user.headers)

    assert response.status_code == 404


async def test_malformed_notification_id_returns_422(client, make_user):
    user = await make_user()

    response = await client.patch("/api/notifications/not-a-uuid/read", headers=user.headers)

    assert response.status_code == 422


async def test_mark_all_read(client, make_user, make_group, make_session):
    _, invitee = await _user_with_notifications(make_user, make_group, make_session, count=2)

    response = await client.patch("/api/notifications/read-all", headers=invitee.headers)

    assert response.status_code == 200, response.text
    assert await _notifications(client, invitee, unread_only=True) == []
    assert len(await _notifications(client, invitee)) == 2
