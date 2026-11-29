"""Game session state machine (F2-03).

States: PROPOSED (nothing to vote), VOTING, TIE_BREAK, CLOSED, CANCELLED.
Transitions covered:
- VOTING -> CLOSED when every invitee responded and every accepted
  participant voted on every active poll;
- VOTING -> TIE_BREAK on a tie (admins notified);
- deadline expired: pending participants auto-declined, abstentions ignored,
  via the read path and via the scheduler tick;
- force-close by a group admin (VOTING / TIE_BREAK -> CLOSED);
- cancel by creator, admin, plain member.
"""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import update

from app.db import engine
from app.orm_models.game_session import GameSessionTable


def _day(offset: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat()


def _past() -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()


async def _respond(client, user, session_id: str, status: str = "accepted"):
    response = await client.post(
        f"/api/gamesessions/{session_id}/respond", json={"status": status}, headers=user.headers
    )
    assert response.status_code == 200, response.text


async def _vote_date(client, user, session_id: str, option_ids: list[str]):
    response = await client.post(
        f"/api/gamesessions/{session_id}/vote/date",
        json={"option_ids": option_ids},
        headers=user.headers,
    )
    assert response.status_code == 200, response.text


async def _vote_game(client, user, session_id: str, option_ids: list[str]):
    response = await client.post(
        f"/api/gamesessions/{session_id}/vote/game",
        json={"option_ids": option_ids},
        headers=user.headers,
    )
    assert response.status_code == 200, response.text


async def _get(client, user, session_id: str) -> dict:
    response = await client.get(f"/api/gamesessions/{session_id}", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


async def _notifications(client, user, notification_type: str) -> list[dict]:
    response = await client.get("/api/notifications/", headers=user.headers)
    assert response.status_code == 200, response.text
    return [n for n in response.json() if n["notification_type"] == notification_type]


async def _expire_deadline(session_id: str) -> None:
    """Move the deadline into the past without going through the API."""
    async with engine.begin() as conn:
        await conn.execute(
            update(GameSessionTable)
            .where(GameSessionTable.id == session_id)
            .values(deadline=datetime.now(timezone.utc) - timedelta(minutes=5))
        )


def _status_of(session: dict, user) -> str:
    return next(p["status"] for p in session["participants"] if p["user_id"] == user.id)


@pytest.fixture
def poll_session(client, make_user, make_group, make_session, make_boardgame):
    """Admin (creator) + two members, date poll and game poll with 2 options
    each. Extra keyword arguments override the session request."""

    async def _make(**overrides):
        admin = await make_user()
        alice = await make_user()
        bob = await make_user()
        group = await make_group(admin, alice, bob)
        game_a = await make_boardgame(admin, "Alpha")
        game_b = await make_boardgame(admin, "Beta")
        payload = {
            "date_selection_type": "poll",
            "date_options": [{"date": _day(3)}, {"date": _day(4)}],
            "fixed_date": None,
            "game_selection_type": "poll",
            "game_options": [
                {"boardgame_id": game_a["id"]},
                {"boardgame_id": game_b["id"]},
            ],
            **overrides,
        }
        session = await make_session(admin, group, **payload)
        assert session["status"] == "voting"
        dates = [o["id"] for o in session["date_poll"]["options"]]
        games = [o["id"] for o in session["game_poll"]["options"]]
        return {
            "admin": admin, "alice": alice, "bob": bob, "group": group,
            "session": session, "id": session["id"],
            "dates": dates, "games": games, "game_ids": [game_a["id"], game_b["id"]],
        }

    return _make


async def _everyone_votes(client, s, date_choice: dict, game_choice: dict):
    for user_key in ("admin", "alice", "bob"):
        user = s[user_key]
        await _vote_date(client, user, s["id"], [s["dates"][date_choice[user_key]]])
        await _vote_game(client, user, s["id"], [s["games"][game_choice[user_key]]])


# ---------------------------------------------------------------------------
# PROPOSED
# ---------------------------------------------------------------------------

async def test_fixed_date_and_game_is_proposed_and_already_final(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    member = await make_user()
    group = await make_group(admin, member)
    session = await make_session(admin, group)

    assert session["status"] == "proposed"
    assert session["final_date"] is not None
    assert session["final_boardgame_id"] == session["fixed_boardgame_id"]

    await _respond(client, member, session["id"])
    assert (await _get(client, admin, session["id"]))["status"] == "proposed"


# ---------------------------------------------------------------------------
# VOTING -> CLOSED
# ---------------------------------------------------------------------------

async def test_closes_when_everyone_responded_and_voted_both_polls(client, poll_session):
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    await _respond(client, s["bob"], s["id"])

    await _everyone_votes(
        client, s,
        date_choice={"admin": 1, "alice": 1, "bob": 0},
        game_choice={"admin": 0, "alice": 0, "bob": 1},
    )

    closed = await _get(client, s["admin"], s["id"])
    assert closed["status"] == "closed"
    winning_date = s["session"]["date_poll"]["options"][1]["date"]
    assert datetime.fromisoformat(closed["final_date"]) == datetime.fromisoformat(winning_date)
    assert closed["final_boardgame_id"] == s["game_ids"][0]


async def test_closing_notifies_every_non_declined_participant(client, poll_session):
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    await _respond(client, s["bob"], s["id"], "declined")

    for user in (s["admin"], s["alice"]):
        await _vote_date(client, user, s["id"], [s["dates"][0]])
        await _vote_game(client, user, s["id"], [s["games"][0]])

    assert (await _get(client, s["admin"], s["id"]))["status"] == "closed"
    assert len(await _notifications(client, s["admin"], "session_closed")) == 1
    assert len(await _notifications(client, s["alice"], "session_closed")) == 1
    assert await _notifications(client, s["bob"], "session_closed") == []


async def test_stays_voting_while_an_invitee_has_not_responded(client, poll_session):
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    # bob never responds

    for user in (s["admin"], s["alice"]):
        await _vote_date(client, user, s["id"], [s["dates"][0]])
        await _vote_game(client, user, s["id"], [s["games"][0]])

    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"


async def test_stays_voting_until_every_accepted_participant_voted_every_poll(
    client, poll_session
):
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    await _respond(client, s["bob"], s["id"])

    for user in (s["admin"], s["alice"], s["bob"]):
        await _vote_date(client, user, s["id"], [s["dates"][0]])
    for user in (s["admin"], s["alice"]):
        await _vote_game(client, user, s["id"], [s["games"][0]])
    # bob has not voted on the game poll yet
    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"

    await _vote_game(client, s["bob"], s["id"], [s["games"][0]])
    assert (await _get(client, s["admin"], s["id"]))["status"] == "closed"


async def test_last_response_can_close_the_session(client, poll_session):
    """Accepted participants already voted; the last pending invitee declines
    and that response alone completes the gate."""
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    for user in (s["admin"], s["alice"]):
        await _vote_date(client, user, s["id"], [s["dates"][0]])
        await _vote_game(client, user, s["id"], [s["games"][1]])
    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"

    await _respond(client, s["bob"], s["id"], "declined")

    closed = await _get(client, s["admin"], s["id"])
    assert closed["status"] == "closed"
    assert closed["final_boardgame_id"] == s["game_ids"][1]


# ---------------------------------------------------------------------------
# VOTING -> TIE_BREAK
# ---------------------------------------------------------------------------

async def test_tie_moves_to_tie_break_and_notifies_only_admins(client, poll_session):
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    await _respond(client, s["bob"], s["id"], "declined")

    # date: 1-1 tie; game: clear winner
    await _vote_date(client, s["admin"], s["id"], [s["dates"][0]])
    await _vote_date(client, s["alice"], s["id"], [s["dates"][1]])
    await _vote_game(client, s["admin"], s["id"], [s["games"][0]])
    await _vote_game(client, s["alice"], s["id"], [s["games"][0]])

    session = await _get(client, s["admin"], s["id"])
    assert session["status"] == "tie_break"
    assert session["final_date"] is None
    assert len(await _notifications(client, s["admin"], "session_tie_break")) == 1
    assert await _notifications(client, s["alice"], "session_tie_break") == []


async def test_votes_are_rejected_during_tie_break(client, poll_session):
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])
    await _respond(client, s["bob"], s["id"], "declined")
    await _vote_date(client, s["admin"], s["id"], [s["dates"][0]])
    await _vote_date(client, s["alice"], s["id"], [s["dates"][1]])
    await _vote_game(client, s["admin"], s["id"], [s["games"][0]])
    await _vote_game(client, s["alice"], s["id"], [s["games"][0]])
    assert (await _get(client, s["admin"], s["id"]))["status"] == "tie_break"

    response = await client.post(
        f"/api/gamesessions/{s['id']}/vote/date",
        json={"option_ids": [s["dates"][0]]},
        headers=s["alice"].headers,
    )
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Deadline
# ---------------------------------------------------------------------------

async def test_expired_deadline_auto_declines_pending_and_counts_cast_votes(
    client, poll_session
):
    s = await poll_session(deadline=_day(1))
    await _respond(client, s["alice"], s["id"])
    # bob stays pending; alice abstains on the game poll
    await _vote_date(client, s["admin"], s["id"], [s["dates"][1]])
    await _vote_date(client, s["alice"], s["id"], [s["dates"][1]])
    await _vote_game(client, s["admin"], s["id"], [s["games"][1]])
    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"

    await _expire_deadline(s["id"])
    session = await _get(client, s["admin"], s["id"])  # read-path reconcile

    assert session["status"] == "closed"
    assert _status_of(session, s["bob"]) == "declined"
    assert session["final_boardgame_id"] == s["game_ids"][1]


async def test_expired_deadline_without_votes_is_a_tie(client, poll_session):
    s = await poll_session(deadline=_past())

    session = await _get(client, s["admin"], s["id"])

    assert session["status"] == "tie_break"
    assert _status_of(session, s["alice"]) == "declined"
    assert _status_of(session, s["bob"]) == "declined"
    assert len(await _notifications(client, s["admin"], "session_tie_break")) == 1


async def test_scheduler_tick_closes_expired_sessions_without_a_read(
    client, poll_session
):
    from app.services.deadline_scheduler import reconcile_expired_sessions

    s = await poll_session(deadline=_day(1))
    await _vote_date(client, s["admin"], s["id"], [s["dates"][0]])
    await _vote_game(client, s["admin"], s["id"], [s["games"][0]])
    await _expire_deadline(s["id"])

    await reconcile_expired_sessions()

    # The scheduler already closed it: the closing notification exists before
    # any GET could have triggered the read-path fallback.
    assert len(await _notifications(client, s["admin"], "session_closed")) == 1
    session = await _get(client, s["admin"], s["id"])
    assert session["status"] == "closed"
    assert _status_of(session, s["alice"]) == "declined"


async def test_expired_session_where_nobody_accepted_is_cancelled(client, poll_session):
    """F1-18: it used to stay VOTING forever and the scheduler re-picked it on
    every tick."""
    from app.repositories.postgresqldb.postgres_gamesessions_repository import (
        PostgresGameSessionsRepository,
    )
    from app.services.deadline_scheduler import reconcile_expired_sessions

    s = await poll_session(deadline=_day(1))
    await _respond(client, s["admin"], s["id"], "declined")
    await _respond(client, s["alice"], s["id"], "declined")
    await _expire_deadline(s["id"])

    await reconcile_expired_sessions()

    session = await _get(client, s["alice"], s["id"])
    assert all(p["status"] == "declined" for p in session["participants"])
    assert session["status"] == "cancelled"
    expired = await PostgresGameSessionsRepository().find_expired_voting_sessions()
    assert all(str(e.id) != s["id"] for e in expired)
    for user in (s["admin"], s["alice"], s["bob"]):
        assert await _notifications(client, user, "session_cancelled") == []


async def test_expired_session_where_nobody_accepted_is_cancelled_on_read(
    client, poll_session
):
    s = await poll_session(deadline=_day(1))
    await _respond(client, s["admin"], s["id"], "declined")
    await _expire_deadline(s["id"])

    assert (await _get(client, s["alice"], s["id"]))["status"] == "cancelled"


async def test_session_is_cancelled_when_everyone_declines_before_the_deadline(
    client, poll_session
):
    s = await poll_session()  # no deadline at all
    await _respond(client, s["admin"], s["id"], "declined")
    await _respond(client, s["alice"], s["id"], "declined")
    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"  # bob pending

    await _respond(client, s["bob"], s["id"], "declined")

    assert (await _get(client, s["admin"], s["id"]))["status"] == "cancelled"


async def test_creator_declining_does_not_cancel_while_others_may_still_join(
    client, poll_session
):
    s = await poll_session(deadline=_day(1))
    await _respond(client, s["admin"], s["id"], "declined")
    await _respond(client, s["alice"], s["id"])

    session = await _get(client, s["admin"], s["id"])
    assert session["status"] == "voting"
    assert _status_of(session, s["bob"]) == "pending"


async def test_scheduler_tick_ignores_sessions_before_their_deadline(client, poll_session):
    from app.services.deadline_scheduler import reconcile_expired_sessions

    s = await poll_session(deadline=_day(1))

    await reconcile_expired_sessions()

    session = await _get(client, s["admin"], s["id"])
    assert session["status"] == "voting"
    assert _status_of(session, s["alice"]) == "pending"


# ---------------------------------------------------------------------------
# Force-close
# ---------------------------------------------------------------------------

async def _force_close(client, user, session_id: str, **body):
    return await client.post(
        f"/api/gamesessions/{session_id}/force-close", json=body, headers=user.headers
    )


async def test_admin_force_closes_a_tie_break_with_explicit_picks(client, poll_session):
    s = await poll_session(deadline=_past())
    assert (await _get(client, s["admin"], s["id"]))["status"] == "tie_break"

    response = await _force_close(
        client, s["admin"], s["id"],
        date_option_id=s["dates"][1], boardgame_option_id=s["games"][1],
    )

    assert response.status_code == 200, response.text
    closed = response.json()
    assert closed["status"] == "closed"
    winning_date = s["session"]["date_poll"]["options"][1]["date"]
    assert datetime.fromisoformat(closed["final_date"]) == datetime.fromisoformat(winning_date)
    assert closed["final_boardgame_id"] == s["game_ids"][1]
    # the admin who closed it is not notified
    assert await _notifications(client, s["admin"], "session_closed") == []


async def test_admin_can_force_close_while_still_voting(client, poll_session):
    s = await poll_session()
    await _respond(client, s["alice"], s["id"])

    response = await _force_close(
        client, s["admin"], s["id"],
        date_option_id=s["dates"][0], boardgame_option_id=s["games"][0],
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "closed"
    assert len(await _notifications(client, s["alice"], "session_closed")) == 1


async def test_member_cannot_force_close(client, poll_session):
    s = await poll_session()

    response = await _force_close(
        client, s["alice"], s["id"],
        date_option_id=s["dates"][0], boardgame_option_id=s["games"][0],
    )

    assert response.status_code == 403
    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"boardgame_option_id": 0}, id="date-pick-missing"),
        pytest.param({"date_option_id": 0}, id="game-pick-missing"),
        pytest.param({"date_option_id": "wrong", "boardgame_option_id": 0}, id="date-pick-unknown"),
        pytest.param({"date_option_id": 0, "boardgame_option_id": "wrong"}, id="game-pick-unknown"),
    ],
)
async def test_force_close_requires_valid_picks_for_active_polls(client, poll_session, body):
    s = await poll_session()
    wrong = s["games"][0]  # a real option id, but of the other poll
    resolved = {
        "date_option_id": {0: s["dates"][0], "wrong": wrong},
        "boardgame_option_id": {0: s["games"][0], "wrong": s["dates"][0]},
    }
    payload = {key: resolved[key][value] for key, value in body.items()}

    response = await _force_close(client, s["admin"], s["id"], **payload)

    assert response.status_code == 400
    assert (await _get(client, s["admin"], s["id"]))["status"] == "voting"


async def test_force_close_is_rejected_on_a_closed_session(client, poll_session):
    s = await poll_session()
    picks = {"date_option_id": s["dates"][0], "boardgame_option_id": s["games"][0]}
    assert (await _force_close(client, s["admin"], s["id"], **picks)).status_code == 200

    assert (await _force_close(client, s["admin"], s["id"], **picks)).status_code == 409


# ---------------------------------------------------------------------------
# Cancel: creator vs admin vs member
# ---------------------------------------------------------------------------

async def _cancel(client, user, session_id: str):
    return await client.patch(f"/api/gamesessions/{session_id}/cancel", headers=user.headers)


@pytest.fixture
def member_session(client, make_user, make_group, make_session):
    """Session created by a plain member (not admin) of a 3-person group."""

    async def _make(**overrides):
        admin = await make_user()
        creator = await make_user()
        other = await make_user()
        group = await make_group(admin, creator, other)
        session = await make_session(creator, group, **overrides)
        return {"admin": admin, "creator": creator, "other": other, "session": session}

    return _make


async def test_creator_can_cancel_their_session(client, member_session):
    s = await member_session()

    response = await _cancel(client, s["creator"], s["session"]["id"])

    assert response.status_code == 200, response.text
    assert (await _get(client, s["creator"], s["session"]["id"]))["status"] == "cancelled"


async def test_admin_can_cancel_a_session_created_by_someone_else(client, member_session):
    s = await member_session()

    assert (await _cancel(client, s["admin"], s["session"]["id"])).status_code == 200
    assert (await _get(client, s["creator"], s["session"]["id"]))["status"] == "cancelled"


async def test_member_who_is_not_the_creator_cannot_cancel(client, member_session):
    s = await member_session()

    assert (await _cancel(client, s["other"], s["session"]["id"])).status_code == 403
    assert (await _get(client, s["creator"], s["session"]["id"]))["status"] == "proposed"


async def test_creator_cannot_cancel_a_closed_session_but_admin_can(
    client, member_session, make_boardgame
):
    s = await member_session(
        date_selection_type="poll",
        date_options=[{"date": _day(3)}],
        fixed_date=None,
    )
    session_id = s["session"]["id"]
    option = s["session"]["date_poll"]["options"][0]["id"]
    await _respond(client, s["admin"], session_id)
    await _respond(client, s["other"], session_id, "declined")
    await _vote_date(client, s["creator"], session_id, [option])
    await _vote_date(client, s["admin"], session_id, [option])
    assert (await _get(client, s["creator"], session_id))["status"] == "closed"

    assert (await _cancel(client, s["creator"], session_id)).status_code == 409
    assert (await _cancel(client, s["admin"], session_id)).status_code == 200
    assert (await _get(client, s["creator"], session_id))["status"] == "cancelled"


async def test_cancelling_twice_is_rejected(client, member_session):
    s = await member_session()
    assert (await _cancel(client, s["creator"], s["session"]["id"])).status_code == 200

    assert (await _cancel(client, s["creator"], s["session"]["id"])).status_code == 409
