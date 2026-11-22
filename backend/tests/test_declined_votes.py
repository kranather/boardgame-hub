"""Declining a session after voting withdraws the votes (F1-20).

Before: `respond` with `declined` only changed the participant status; the
votes stayed in the polls and `_tally_winners` still counted them, so someone
who is not coming still decided date and game.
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


async def _vote(client, user, session_id: str, poll: str, option_id: str):
    response = await client.post(
        f"/api/gamesessions/{session_id}/vote/{poll}", json={"option_ids": [option_id]}, headers=user.headers
    )
    assert response.status_code == 200, response.text


async def _get(client, user, session_id: str) -> dict:
    response = await client.get(f"/api/gamesessions/{session_id}", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def three_voters(client, make_user, make_group, make_session, make_boardgame):
    """admin, alice, bob all accepted; date poll and game poll, 2 options each."""

    async def _make():
        admin = await make_user()
        alice = await make_user()
        bob = await make_user()
        group = await make_group(admin, alice, bob)
        game_a = await make_boardgame(admin)
        game_b = await make_boardgame(admin)
        session = await make_session(
            admin, group,
            date_selection_type="poll",
            date_options=[{"date": _day(3)}, {"date": _day(4)}],
            fixed_date=None,
            game_selection_type="poll",
            game_options=[{"boardgame_id": game_a["id"]}, {"boardgame_id": game_b["id"]}],
        )
        await _respond(client, alice, session["id"])
        await _respond(client, bob, session["id"])
        return {
            "admin": admin, "alice": alice, "bob": bob, "session": session, "id": session["id"],
            "dates": [o["id"] for o in session["date_poll"]["options"]],
            "games": [o["id"] for o in session["game_poll"]["options"]],
            "game_ids": [game_a["id"], game_b["id"]],
        }

    return _make


async def test_declining_removes_the_users_votes(client, three_voters):
    s = await three_voters()
    await _vote(client, s["alice"], s["id"], "date", s["dates"][0])
    await _vote(client, s["alice"], s["id"], "game", s["games"][0])

    await _respond(client, s["alice"], s["id"], "declined")

    session = await _get(client, s["admin"], s["id"])
    assert all(v["user_id"] != s["alice"].id for v in session["date_poll"]["votes"])
    assert all(v["user_id"] != s["alice"].id for v in session["game_poll"]["votes"])


async def test_declined_votes_no_longer_break_a_tie(client, three_voters):
    """alice votes A then declines; admin votes A, bob votes B. With alice's
    vote still counted A would win 2-1; without it it is 1-1."""
    s = await three_voters()
    await _vote(client, s["alice"], s["id"], "date", s["dates"][0])
    await _respond(client, s["alice"], s["id"], "declined")

    await _vote(client, s["admin"], s["id"], "date", s["dates"][0])
    await _vote(client, s["bob"], s["id"], "date", s["dates"][1])
    for user in (s["admin"], s["bob"]):
        await _vote(client, user, s["id"], "game", s["games"][0])

    assert (await _get(client, s["admin"], s["id"]))["status"] == "tie_break"


async def test_accepting_again_requires_voting_again(client, three_voters):
    s = await three_voters()
    await _vote(client, s["alice"], s["id"], "date", s["dates"][0])
    await _respond(client, s["alice"], s["id"], "declined")
    await _respond(client, s["alice"], s["id"], "accepted")

    session = await _get(client, s["admin"], s["id"])
    alice = next(p for p in session["participants"] if p["user_id"] == s["alice"].id)
    assert alice["status"] == "accepted"
    assert all(v["user_id"] != s["alice"].id for v in session["date_poll"]["votes"])


async def test_accepting_keeps_existing_votes(client, three_voters):
    """Non-regression: an accepted participant re-confirming keeps the votes."""
    s = await three_voters()
    await _vote(client, s["alice"], s["id"], "date", s["dates"][0])

    await _respond(client, s["alice"], s["id"], "accepted")

    session = await _get(client, s["admin"], s["id"])
    assert any(v["user_id"] == s["alice"].id for v in session["date_poll"]["votes"])
