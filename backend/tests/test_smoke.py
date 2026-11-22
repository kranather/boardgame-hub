async def test_health(client):
    response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


async def test_root(client):
    response = await client.get("/api/")

    assert response.status_code == 200
    assert "message" in response.json()
