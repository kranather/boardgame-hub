"""Voting on session polls (F1-03).

Regressions covered:
- anyone authenticated could vote on any session (no participant check);
- `option_ids=[A, A, A]` counted as three votes for A;
- unknown option ids were stored and later broke the closure tally (500).
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest


def _day(offset: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat()


async def _respond(client, user, session_id: str, status: str = "accepted"):
    response = await client.post(
        f"/api/gamesessions/{session_id}/respond", json={"status": status}, headers=user.headers
    )
    assert response.status_code == 200, response.text


async def _get_session(client, user, session_id: str) -> dict:
    response = await client.get(f"/api/gamesessions/{session_id}", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


def _votes_of(poll: dict, user) -> list[dict]:
    return [v for v in poll["votes"] if v["user_id"] == user.id]


@pytest.fixture
def date_poll_session(client, make_user, make_group, make_session):
    """Admin + `voter` (accepted) + `waiting` (pending, keeps the session in
    VOTING so it does not close while a test votes). Date poll with 2 options,
    fixed game."""

    async def _make():
        admin = await make_user()
        voter = await make_user()
        waiting = await make_user()
        group = await make_group(admin, voter, waiting)
        session = await make_session(
            admin,
            group,
            date_selection_type="poll",
            date_options=[{"date": _day(3)}, {"date": _day(4)}],
            fixed_date=None,
        )
        assert session["status"] == "voting"
        await _respond(client, voter, session["id"])
        option_a, option_b = (o["id"] for o in session["date_poll"]["options"])
        return {
            "admin": admin, "voter": voter, "waiting": waiting, "group": group,
            "session": session, "a": option_a, "b": option_b,
        }

    return _make


async def _vote_date(client, user, session_id: str, option_ids: list[str]):
    return await client.post(
        f"/api/gamesessions/{session_id}/vote/date",
        json={"option_ids": option_ids},
        headers=user.headers,
    )


# ---------------------------------------------------------------------------
# Who may vote
# ---------------------------------------------------------------------------

async def test_outsider_cannot_vote(client, make_user, date_poll_session):
    ctx = await date_poll_session()
    outsider = await make_user()

    response = await _vote_date(client, outsider, ctx["session"]["id"], [ctx["a"]])

    assert response.status_code == 403
    session = await _get_session(client, ctx["admin"], ctx["session"]["id"])
    assert session["date_poll"]["votes"] == []


async def test_pending_participant_cannot_vote(client, date_poll_session):
    ctx = await date_poll_session()

    response = await _vote_date(client, ctx["waiting"], ctx["session"]["id"], [ctx["a"]])

    assert response.status_code == 403


async def test_declined_participant_cannot_vote(client, date_poll_session):
    ctx = await date_poll_session()
    await _respond(client, ctx["waiting"], ctx["session"]["id"], status="declined")

    response = await _vote_date(client, ctx["waiting"], ctx["session"]["id"], [ctx["a"]])

    assert response.status_code == 403


# ---------------------------------------------------------------------------
# Ballot validation
# ---------------------------------------------------------------------------

async def test_duplicate_option_ids_count_once(client, date_poll_session):
    ctx = await date_poll_session()

    response = await _vote_date(
        client, ctx["voter"], ctx["session"]["id"], [ctx["a"], ctx["a"], ctx["a"]]
    )

    assert response.status_code == 200, response.text
    session = await _get_session(client, ctx["admin"], ctx["session"]["id"])
    assert [v["option_id"] for v in _votes_of(session["date_poll"], ctx["voter"])] == [ctx["a"]]


async def test_unknown_option_is_rejected_and_nothing_is_stored(client, date_poll_session):
    ctx = await date_poll_session()

    response = await _vote_date(
        client, ctx["voter"], ctx["session"]["id"], [ctx["a"], str(uuid.uuid4())]
    )

    assert response.status_code == 400
    session = await _get_session(client, ctx["admin"], ctx["session"]["id"])
    assert _votes_of(session["date_poll"], ctx["voter"]) == []


async def test_revote_replaces_previous_votes(client, date_poll_session):
    ctx = await date_poll_session()
    await _vote_date(client, ctx["voter"], ctx["session"]["id"], [ctx["a"]])

    response = await _vote_date(client, ctx["voter"], ctx["session"]["id"], [ctx["b"]])

    assert response.status_code == 200, response.text
    session = await _get_session(client, ctx["admin"], ctx["session"]["id"])
    assert [v["option_id"] for v in _votes_of(session["date_poll"], ctx["voter"])] == [ctx["b"]]


async def test_multiple_distinct_options_are_allowed(client, date_poll_session):
    ctx = await date_poll_session()

    response = await _vote_date(client, ctx["voter"], ctx["session"]["id"], [ctx["a"], ctx["b"]])

    assert response.status_code == 200, response.text
    session = await _get_session(client, ctx["admin"], ctx["session"]["id"])
    assert {v["option_id"] for v in _votes_of(session["date_poll"], ctx["voter"])} == {ctx["a"], ctx["b"]}


# ---------------------------------------------------------------------------
# Game poll + expansions
# ---------------------------------------------------------------------------

@pytest.fixture
def game_poll_session(client, make_user, make_group, make_session, make_boardgame):
    async def _make():
        admin = await make_user()
        voter = await make_user()
        waiting = await make_user()
        group = await make_group(admin, voter, waiting)
        base_game = await make_boardgame(admin)
        other_game = await make_boardgame(admin)
        expansion = await make_boardgame(admin)
        session = await make_session(
            admin,
            group,
            game_selection_type="poll",
            game_options=[
                {"boardgame_id": base_game["id"], "expansion_ids": [expansion["id"]]},
                {"boardgame_id": other_game["id"]},
            ],
        )
        assert session["status"] == "voting"
        await _respond(client, voter, session["id"])
        with_expansion, without_expansion = session["game_poll"]["options"]
        return {
            "admin": admin, "voter": voter, "session": session, "expansion": expansion["id"],
            "with_exp": with_expansion["id"], "without_exp": without_expansion["id"],
        }

    return _make


async def _vote_game(client, user, session_id: str, option_ids, expansion_votes=None):
    payload = {"option_ids": option_ids}
    if expansion_votes is not None:
        payload["expansion_votes"] = expansion_votes
    return await client.post(
        f"/api/gamesessions/{session_id}/vote/game", json=payload, headers=user.headers
    )


async def test_game_vote_with_offered_expansion_is_stored(client, game_poll_session):
    ctx = await game_poll_session()

    response = await _vote_game(
        client, ctx["voter"], ctx["session"]["id"], [ctx["with_exp"]],
        {ctx["with_exp"]: [ctx["expansion"], ctx["expansion"]]},
    )

    assert response.status_code == 200, response.text
    session = await _get_session(client, ctx["admin"], ctx["session"]["id"])
    [vote] = _votes_of(session["game_poll"], ctx["voter"])
    assert vote["option_id"] == ctx["with_exp"]
    assert vote["expansion_ids"] == [ctx["expansion"]]


async def test_expansion_not_offered_by_option_is_rejected(client, game_poll_session):
    ctx = await game_poll_session()

    response = await _vote_game(
        client, ctx["voter"], ctx["session"]["id"], [ctx["without_exp"]],
        {ctx["without_exp"]: [ctx["expansion"]]},
    )

    assert response.status_code == 400


async def test_expansion_votes_for_unvoted_option_are_rejected(client, game_poll_session):
    ctx = await game_poll_session()

    response = await _vote_game(
        client, ctx["voter"], ctx["session"]["id"], [ctx["without_exp"]],
        {ctx["with_exp"]: [ctx["expansion"]]},
    )

    assert response.status_code == 400


async def test_unknown_game_option_is_rejected(client, game_poll_session):
    ctx = await game_poll_session()

    response = await _vote_game(client, ctx["voter"], ctx["session"]["id"], [str(uuid.uuid4())])

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Closure still works with the new atomic vote storage
# ---------------------------------------------------------------------------

async def test_session_closes_when_every_accepted_participant_voted(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)
    session = await make_session(
        admin, group,
        date_selection_type="poll",
        date_options=[{"date": _day(3)}, {"date": _day(4)}],
        fixed_date=None,
    )
    await _respond(client, member, session["id"])
    winner = session["date_poll"]["options"][1]

    assert (await _vote_date(client, admin, session["id"], [winner["id"]])).status_code == 200
    assert (await _vote_date(client, member, session["id"], [winner["id"], winner["id"]])).status_code == 200

    closed = await _get_session(client, admin, session["id"])
    assert closed["status"] == "closed"
    assert datetime.fromisoformat(closed["final_date"]) == datetime.fromisoformat(winner["date"])
