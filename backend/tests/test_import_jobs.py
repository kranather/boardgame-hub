"""The BGG collection import keeps its state in the table import_jobs (F4-06)."""
import asyncio
import uuid

import pytest
from sqlalchemy import text

from app.api import bgg_router
from app.db import engine
from app.repositories.postgresqldb.postgres_import_job_repository import PostgresImportJobRepository

COLLECTION = (
    b'<items><item objectid="13"><name>Catan</name></item>'
    b'<item objectid="822"><name>Carcassonne</name></item></items>'
)
THINGS = {
    "13": '<item type="boardgame" id="13"><name type="primary" value="Catan"/><yearpublished value="1995"/></item>',
    "822": '<item type="boardgame" id="822"><name type="primary" value="Carcassonne"/><yearpublished value="2000"/></item>',
}


@pytest.fixture
def fake_bgg(monkeypatch):
    """BGG answers from memory; `gate` holds the import until released."""
    import xml.etree.ElementTree as ET

    gate = asyncio.Event()
    gate.set()

    async def fetch_collection(client, username):
        await gate.wait()
        return COLLECTION

    async def fetch_batch(client, ids):
        return [ET.fromstring(THINGS[i]) for i in ids]

    monkeypatch.setattr(bgg_router, "BGG_API_TOKEN", "token")
    monkeypatch.setattr(bgg_router, "BGG_IMPORT_THROTTLE_SECONDS", 0)
    monkeypatch.setattr(bgg_router, "_fetch_bgg_collection", fetch_collection)
    monkeypatch.setattr(bgg_router, "_fetch_bgg_things_batch", fetch_batch)
    return gate


async def _with_bgg_username(client, user):
    response = await client.patch("/api/users/me", json={"bgg_username": "someone"}, headers=user.headers)
    assert response.status_code == 200, response.text


async def _wait_for_imports():
    for task in list(bgg_router._running_imports):
        await task


async def test_the_state_is_in_the_database_and_reaches_done(client, make_user, fake_bgg):
    user = await make_user()
    await _with_bgg_username(client, user)

    started = await client.post("/api/bgg/import-collection/start", headers=user.headers)
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "running"
    await _wait_for_imports()

    # read from the table, not from process memory: a new repository sees it
    job = await PostgresImportJobRepository().get(uuid.UUID(user.id))
    assert job is not None and job.status == "done"
    assert (job.total, job.processed, job.imported, job.errors) == (2, 2, 2, 0)
    assert sorted(job.games) == ["Carcassonne", "Catan"]
    status = await client.get("/api/bgg/import-collection/status", headers=user.headers)
    assert status.json()["status"] == "done"


async def test_a_second_start_while_running_is_refused(client, make_user, fake_bgg):
    user = await make_user()
    await _with_bgg_username(client, user)
    fake_bgg.clear()  # the first import waits for BGG

    first = await client.post("/api/bgg/import-collection/start", headers=user.headers)
    second = await client.post("/api/bgg/import-collection/start", headers=user.headers)

    assert first.status_code == 200 and second.status_code == 409
    fake_bgg.set()
    await _wait_for_imports()


async def test_acknowledge_returns_the_result_and_clears_it(client, make_user, fake_bgg):
    user = await make_user()
    await _with_bgg_username(client, user)
    fake_bgg.clear()
    await client.post("/api/bgg/import-collection/start", headers=user.headers)

    running = await client.post("/api/bgg/import-collection/acknowledge", headers=user.headers)
    assert running.status_code == 409

    fake_bgg.set()
    await _wait_for_imports()
    done = await client.post("/api/bgg/import-collection/acknowledge", headers=user.headers)
    assert done.status_code == 200 and done.json()["imported"] == 2

    assert (await client.get("/api/bgg/import-collection/status", headers=user.headers)).json()["status"] == "idle"
    again = await client.post("/api/bgg/import-collection/acknowledge", headers=user.headers)
    assert again.status_code == 404


async def test_a_new_import_replaces_a_finished_one(client, make_user, fake_bgg):
    user = await make_user()
    await _with_bgg_username(client, user)
    await client.post("/api/bgg/import-collection/start", headers=user.headers)
    await _wait_for_imports()

    again = await client.post("/api/bgg/import-collection/start", headers=user.headers)

    assert again.status_code == 200 and again.json()["status"] == "running"
    await _wait_for_imports()


async def test_an_import_running_at_restart_becomes_an_error(client, make_user):
    user = await make_user()
    repo = PostgresImportJobRepository()
    await repo.start(uuid.UUID(user.id))  # running, and no task: the process died

    await bgg_router.mark_interrupted_imports()

    job = await repo.get(uuid.UUID(user.id))
    assert job is not None and job.status == "error"
    assert job.error_message == bgg_router.INTERRUPTED_MESSAGE
    # and the user can start again
    assert await repo.start(uuid.UUID(user.id)) is not None


async def test_the_task_is_kept_until_it_ends(client, make_user, fake_bgg):
    user = await make_user()
    await _with_bgg_username(client, user)
    fake_bgg.clear()

    await client.post("/api/bgg/import-collection/start", headers=user.headers)

    assert len(bgg_router._running_imports) == 1
    fake_bgg.set()
    await _wait_for_imports()
    await asyncio.sleep(0)  # the done callback
    assert not bgg_router._running_imports


async def test_deleting_the_account_deletes_its_import(client, make_user):
    user = await make_user()
    await PostgresImportJobRepository().start(uuid.UUID(user.id))

    response = await client.request(
        "DELETE", "/api/users/me", json={"confirm_nickname": user.nickname}, headers=user.headers
    )

    assert response.status_code == 200, response.text
    async with engine.connect() as conn:
        left = (await conn.execute(text("SELECT count(*) FROM import_jobs WHERE user_id = :u"), {"u": user.id})).scalar_one()
    assert left == 0
