"""Every endpoint declares what it answers (F4-09), so the OpenAPI schema
(/docs, /openapi.json) is complete and the answers are validated."""
from fastapi.routing import APIRoute

# Not JSON: redirects, the ICS feed
NOT_JSON = {
    ("GET", "/api/auth/verify-email"),
    ("GET", "/api/calendars/feed.ics"),
    ("GET", "/api/auth/google/login"),
    ("GET", "/api/auth/google/callback"),
    ("GET", "/api/auth/google/reauthorize"),
    ("GET", "/api/auth/google/reauthorize-callback"),
}


def _routes():
    from server import app

    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api"):
            for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
                yield method, route.path, route


def test_every_json_endpoint_has_a_response_model():
    missing = [
        f"{method} {path}"
        for method, path, route in _routes()
        if route.response_model is None and (method, path) not in NOT_JSON
    ]
    assert not missing, f"endpoints without a response_model: {missing}"


def test_the_exceptions_are_real_endpoints():
    """A renamed route must not stay in the list of exceptions."""
    existing = {(method, path) for method, path, _ in _routes()}
    assert NOT_JSON <= existing, NOT_JSON - existing


async def test_a_confirmation_is_a_message_object(client, make_user):
    user = await make_user()
    response = await client.patch("/api/notifications/read-all", headers=user.headers)
    assert response.status_code == 200
    assert response.json() == {"message": "All notifications marked as read"}


async def test_the_service_endpoints_keep_their_shape(client):
    assert (await client.get("/api/health")).json() == {"status": "healthy"}
    info = (await client.get("/api/")).json()
    assert info["message"] == "Board Game Organizer API" and info["version"]
