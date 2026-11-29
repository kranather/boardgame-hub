"""Default timestamps (F1-17).

Regression: `created_at: datetime = now_iso()` on the Pydantic "New*Db"
models was evaluated once, when the module was imported. Every row created
without an explicit timestamp (e.g. group direct-invite notifications) got
the backend start time, breaking ordering and the times shown in the UI.
"""
import asyncio
import uuid
from datetime import datetime

import pytest


@pytest.mark.parametrize(
    ("module", "model", "field", "required"),
    [
        ("notification_repo", "NewNotificationDb", "created_at",
         {"id": uuid.uuid4(), "user_id": uuid.uuid4(), "notification_type": "group_invite",
          "title": "t", "message": "m", "data": None}),
        ("boardgame_repo", "NewBoardGameDb", "created_at",
         {"id": uuid.uuid4(), "canonical_name": "Game"}),
        ("user_libraries_repo", "UserLibraryGameDb", "added_at",
         {"boardgame_id": uuid.uuid4()}),
    ],
)
async def test_default_timestamp_is_computed_per_instance(module, model, field, required):
    import importlib

    cls = getattr(importlib.import_module(f"app.repositories.models.{module}"), model)

    first = cls(**required)
    await asyncio.sleep(0.01)
    second = cls(**required)

    assert getattr(second, field) > getattr(first, field)


async def test_direct_invite_notifications_get_creation_time(client, make_user, make_group):
    admin = await make_user()
    invitee = await make_user()
    first_group = await make_group(admin, name="First")
    second_group = await make_group(admin, name="Second")

    for group in (first_group, second_group):
        response = await client.post(
            f"/api/playgroups/{group['id']}/direct-invite",
            json={"identifier": invitee.nickname},
            headers=admin.headers,
        )
        assert response.status_code == 200, response.text
        await asyncio.sleep(0.05)

    response = await client.get("/api/notifications/", headers=invitee.headers)
    assert response.status_code == 200, response.text
    invites = [n for n in response.json() if n["notification_type"] == "group_invite"]

    # Newest first, with distinct timestamps.
    assert [n["data"]["group_id"] for n in invites] == [second_group["id"], first_group["id"]]
    newest, oldest = (datetime.fromisoformat(n["created_at"]) for n in invites)
    assert newest > oldest
