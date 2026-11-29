"""F4-06: the synchronous POST /api/bgg/import-collection is gone.

The app imports a collection only through the async job (start, status,
acknowledge), since v0.1.0. The old endpoint held the request open for
minutes and duplicated the import logic.
"""


async def test_sync_collection_import_endpoint_is_gone(client, make_user):
    user = await make_user()

    response = await client.post("/api/bgg/import-collection", headers=user.headers)

    assert response.status_code == 404


async def test_async_collection_import_endpoints_still_exist(client, make_user):
    user = await make_user()

    response = await client.get("/api/bgg/import-collection/status", headers=user.headers)

    assert response.status_code == 200
