"""Leaving or being removed from a group withdraws the user from its open
sessions (F1-19).

Open sessions (proposed / voting / tie_break): the user becomes `declined`,
their votes are dropped and voting sessions are re-evaluated. Closed and
cancelled sessions are history and stay untouched. On top of that every
session endpoint checks the current group membership (see the authorization
matrix).
"""
from datetime import datetime, timedelta, timezone

import pytest


def _day(offset: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat()


async def _respond(client, user, session_id: str, status: str = "accepted"):
    response = await client.post(
        f"/api/gamesessions/{session_id}/respond", json={"status": status}, headers=user.headers
    )
    assert response.status_code == 200, response.text


async def _vote_date(client, user, session_id: str, option_id: str):
    response = await client.post(
        f"/api/gamesessions/{session_id}/vote/date", json={"option_ids": [option_id]}, headers=user.headers
    )
    assert response.status_code == 200, response.text


async def _get(client, user, session_id: str) -> dict:
    response = await client.get(f"/api/gamesessions/{session_id}", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


def _status_of(session: dict, user) -> str:
    return next(p["status"] for p in session["participants"] if p["user_id"] == user.id)


@pytest.fixture
def group_with_poll(client, make_user, make_group, make_session):
    """admin + leaver + waiting; date poll with 2 options. `leaver` accepted."""

    async def _make(**overrides):
        admin = await make_user()
        leaver = await make_user()
        waiting = await make_user()
        group = await make_group(admin, leaver, waiting)
        session = await make_session(
            admin, group,
            date_selection_type="poll",
            date_options=[{"date": _day(3)}, {"date": _day(4)}],
            fixed_date=None,
            **overrides,
        )
        await _respond(client, leaver, session["id"])
        a, b = (o["id"] for o in session["date_poll"]["options"])
        return {
            "admin": admin, "leaver": leaver, "waiting": waiting,
            "group": group, "session": session, "id": session["id"], "a": a, "b": b,
        }

    return _make


async def _leave(client, s, how: str):
    if how == "removed":
        response = await client.delete(
            f"/api/playgroups/{s['group']['id']}/members/{s['leaver'].id}", headers=s["admin"].headers
        )
    else:
        response = await client.post(
            f"/api/playgroups/{s['group']['id']}/leave", headers=s["leaver"].headers
        )
    assert response.status_code == 200, response.text


HOW = pytest.mark.parametrize("how", ["removed", "left"])


@HOW
async def test_user_becomes_declined_and_votes_are_dropped(client, group_with_poll, how):
    s = await group_with_poll()
    await _vote_date(client, s["leaver"], s["id"], s["a"])

    await _leave(client, s, how)

    session = await _get(client, s["admin"], s["id"])
    assert session["status"] == "voting"  # `waiting` still pending
    assert _status_of(session, s["leaver"]) == "declined"
    assert all(v["user_id"] != s["leaver"].id for v in session["date_poll"]["votes"])


@HOW
async def test_leaving_can_complete_the_closure_gate(client, group_with_poll, how):
    """Admin voted; `waiting` declined; only the leaver's vote was missing."""
    s = await group_with_poll()
    await _respond(client, s["waiting"], s["id"], "declined")
    await _vote_date(client, s["admin"], s["id"], s["b"])
    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"

    await _leave(client, s, how)

    closed = await _get(client, s["admin"], s["id"])
    assert closed["status"] == "closed"
    winning = s["session"]["date_poll"]["options"][1]["date"]
    assert datetime.fromisoformat(closed["final_date"]) == datetime.fromisoformat(winning)


async def test_dropped_votes_no_longer_decide_the_winner(client, group_with_poll):
    """Before: leaver + waiting vote A, admin votes B -> A would win.
    After the leaver is removed it is 1-1: tie_break."""
    s = await group_with_poll()
    await _respond(client, s["waiting"], s["id"])
    await _vote_date(client, s["leaver"], s["id"], s["a"])
    await _vote_date(client, s["admin"], s["id"], s["b"])
    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"

    await _leave(client, s, "removed")
    await _vote_date(client, s["waiting"], s["id"], s["a"])

    assert (await _get(client, s["admin"], s["id"]))["status"] == "tie_break"


async def test_proposed_sessions_mark_the_user_declined(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    leaver = await make_user()
    group = await make_group(admin, leaver)
    session = await make_session(admin, group)  # fixed date and game -> proposed
    await _respond(client, leaver, session["id"])

    response = await client.post(f"/api/playgroups/{group['id']}/leave", headers=leaver.headers)
    assert response.status_code == 200, response.text

    after = await _get(client, admin, session["id"])
    assert after["status"] == "proposed"
    assert _status_of(after, leaver) == "declined"


async def test_closed_sessions_are_left_untouched(client, group_with_poll):
    s = await group_with_poll()
    await _respond(client, s["waiting"], s["id"], "declined")
    await _vote_date(client, s["admin"], s["id"], s["a"])
    await _vote_date(client, s["leaver"], s["id"], s["a"])
    assert (await _get(client, s["admin"], s["id"]))["status"] == "closed"

    await _leave(client, s, "removed")

    session = await _get(client, s["admin"], s["id"])
    assert session["status"] == "closed"
    assert _status_of(session, s["leaver"]) == "accepted"
    assert any(v["user_id"] == s["leaver"].id for v in session["date_poll"]["votes"])


async def test_sessions_of_other_groups_are_left_untouched(
    client, make_user, make_group, make_session, group_with_poll
):
    s = await group_with_poll()
    other_group = await make_group(s["admin"], s["leaver"])
    other = await make_session(s["admin"], other_group)
    await _respond(client, s["leaver"], other["id"])

    await _leave(client, s, "removed")

    assert _status_of(await _get(client, s["leaver"], other["id"]), s["leaver"]) == "accepted"


async def test_removed_creator_can_no_longer_cancel(client, make_user, make_group, make_session):
    admin = await make_user()
    creator = await make_user()
    group = await make_group(admin, creator)
    session = await make_session(creator, group)

    response = await client.delete(
        f"/api/playgroups/{group['id']}/members/{creator.id}", headers=admin.headers
    )
    assert response.status_code == 200, response.text

    cancel = await client.patch(f"/api/gamesessions/{session['id']}/cancel", headers=creator.headers)
    assert cancel.status_code == 403
    assert (await _get(client, admin, session["id"]))["status"] == "proposed"
