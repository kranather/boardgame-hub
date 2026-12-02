"""CSRF (F4-04): a request that changes data and is authenticated only by the
cookie needs the custom header the frontend adds; Bearer requests and reads do
not."""
from app.helpers.helper_user_service import CSRF_HEADER, CSRF_HEADER_VALUE

CSRF = {CSRF_HEADER: CSRF_HEADER_VALUE}


def _cookie(user) -> dict[str, str]:
    """The auth cookie, as the browser sends it (Cookie header, not the
    deprecated per-request `cookies=`)."""
    return {"Cookie": f"auth_token={user.token}"}


async def test_cookie_write_without_the_header_is_refused(client, make_user):
    user = await make_user()

    response = await client.patch(
        "/api/users/me", json={"theme_preference": "light"}, headers=_cookie(user)
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Missing CSRF header"
    # and nothing changed
    me = await client.get("/api/auth/me", headers=user.headers)
    assert me.json()["theme_preference"] != "light"


async def test_cookie_write_with_a_wrong_header_value_is_refused(client, make_user):
    user = await make_user()

    response = await client.patch(
        "/api/users/me",
        json={"theme_preference": "light"},
        headers={**_cookie(user), CSRF_HEADER: "something-else"},
    )

    assert response.status_code == 403


async def test_cookie_write_with_the_header_works(client, make_user):
    user = await make_user()

    response = await client.patch(
        "/api/users/me",
        json={"theme_preference": "light"},
        headers={**_cookie(user), **CSRF},
    )

    assert response.status_code == 200, response.text
    assert response.json()["theme_preference"] == "light"


async def test_every_unsafe_method_needs_the_header_with_the_cookie(client, make_user):
    user = await make_user()

    for method, url in (
        ("POST", "/api/users/me/calendar-token"),
        ("PATCH", "/api/users/me"),
        ("DELETE", "/api/users/me/google-calendar"),
    ):
        response = await client.request(method, url, json={}, headers=_cookie(user))
        assert response.status_code == 403, (method, url, response.text)


async def test_cookie_reads_do_not_need_the_header(client, make_user):
    user = await make_user()

    response = await client.get("/api/auth/me", headers=_cookie(user))

    assert response.status_code == 200


async def test_bearer_requests_do_not_need_the_header(client, make_user):
    user = await make_user()

    response = await client.patch(
        "/api/users/me", json={"theme_preference": "light"}, headers=user.headers
    )

    assert response.status_code == 200, response.text


async def test_bearer_wins_over_the_cookie(client, make_user):
    """With the Authorization header the cookie is not what authenticates."""
    user = await make_user()
    other = await make_user()

    response = await client.patch(
        "/api/users/me",
        json={"theme_preference": "light"},
        headers={**user.headers, **_cookie(other)},
    )

    assert response.status_code == 200
    assert response.json()["id"] == user.id


async def test_a_wrong_cookie_without_the_header_still_asks_for_nothing_it_cannot_use(client):
    """No token at all: 401, as before (not 403)."""
    response = await client.patch("/api/users/me", json={"theme_preference": "light"})
    assert response.status_code == 401
