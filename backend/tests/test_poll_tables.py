"""The polls of a session as tables: polls, options, votes (F6-01c), and the
migration that moves them out of the two JSONB columns."""
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, time, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db import engine
from app.repositories.models.game_session_repo import DatePollDb, GamePollDb
from tests.conftest import BACKEND_DIR
from tests.test_foreign_keys import _insert_group, _insert_session, _insert_user

PREVIOUS_REVISION = "1a2b3c4d5e6f"


def _alembic(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
    )


def _days(n: int) -> list[str]:
    start = datetime.now(timezone.utc) + timedelta(days=3)
    return [(start + timedelta(days=i)).isoformat() for i in range(n)]


# --- through the API ------------------------------------------------------------------------

async def test_changing_a_vote_keeps_one_vote_per_option_and_drops_the_others(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    # someone who has not voted yet: the session stays open after the first vote
    other = await make_user()
    group = await make_group(admin, other)
    session = await make_session(
        admin, group, date_selection_type="poll", fixed_date=None,
        date_options=[{"date": d} for d in _days(3)],
    )
    a, b, _c = (o["id"] for o in session["date_poll"]["options"])
    vote = f"/api/gamesessions/{session['id']}/vote/date"

    first = await client.post(vote, json={"option_ids": [a, b]}, headers=admin.headers)
    again = await client.post(vote, json={"option_ids": [b]}, headers=admin.headers)
    same = await client.post(vote, json={"option_ids": [b]}, headers=admin.headers)

    assert (first.status_code, again.status_code, same.status_code) == (200, 200, 200), same.text
    got = await client.get(f"/api/gamesessions/{session['id']}", headers=admin.headers)
    votes = got.json()["date_poll"]["votes"]
    assert [(v["user_id"], v["option_id"]) for v in votes] == [(admin.id, b)]


async def test_options_keep_their_order_and_a_new_one_goes_last(client, make_user, make_group, make_session):
    admin = await make_user()
    group = await make_group(admin)
    days = _days(3)
    session = await make_session(
        admin, group, date_selection_type="poll", fixed_date=None,
        date_options=[{"date": d} for d in days[:2]],
    )

    added = await client.post(
        f"/api/gamesessions/{session['id']}/poll/date/options",
        json={"date": days[2]},
        headers=admin.headers,
    )
    got = await client.get(f"/api/gamesessions/{session['id']}", headers=admin.headers)

    assert added.status_code == 200, added.text
    dates = [o["date"][:10] for o in got.json()["date_poll"]["options"]]
    assert dates == [d[:10] for d in days]


# --- the schema ---------------------------------------------------------------------------

async def _poll(conn, session: str, poll_type: str) -> str:
    poll = str(uuid.uuid4())
    await conn.execute(text(
        "INSERT INTO session_polls (id, gamesession_id, poll_type) VALUES (:p, :s, :t)"
    ), {"p": poll, "s": session, "t": poll_type})
    return poll


async def test_one_poll_of_each_kind_and_an_option_is_a_day_or_a_game(client):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        session = await _insert_session(conn, await _insert_group(conn, owner), owner)
        poll = await _poll(conn, session, "date")
    async with engine.connect() as conn:
        with pytest.raises(IntegrityError):
            await _poll(conn, session, "date")
        await conn.rollback()
        with pytest.raises(IntegrityError):
            await _poll(conn, session, "colour")
        await conn.rollback()
        with pytest.raises(IntegrityError):  # neither a day nor a game
            await conn.execute(text(
                "INSERT INTO poll_options (id, poll_id, position) VALUES (gen_random_uuid(), :p, 0)"
            ), {"p": poll})
        await conn.rollback()


async def test_a_deleted_session_takes_polls_options_and_votes_and_a_deleted_user_their_votes(client):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        voter = await _insert_user(conn)
        session = await _insert_session(conn, await _insert_group(conn, owner), owner)
        poll = await _poll(conn, session, "date")
        option = str(uuid.uuid4())
        await conn.execute(text(
            "INSERT INTO poll_options (id, poll_id, position, option_date) VALUES (:o, :p, 0, now())"
        ), {"o": option, "p": poll})
        for user in (owner, voter):
            await conn.execute(text(
                "INSERT INTO poll_votes (option_id, user_id, voted_at) VALUES (:o, :u, now())"
            ), {"o": option, "u": user})

        await conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": voter})
        votes_after_user = (await conn.execute(text("SELECT count(*) FROM poll_votes WHERE option_id = :o"), {"o": option})).scalar()
        await conn.execute(text("DELETE FROM gamesessions WHERE id = :s"), {"s": session})
        left = (await conn.execute(text(
            "SELECT (SELECT count(*) FROM session_polls WHERE id = :p) + "
            "(SELECT count(*) FROM poll_options WHERE id = :o) + "
            "(SELECT count(*) FROM poll_votes WHERE option_id = :o)"
        ), {"p": poll, "o": option})).scalar()
    assert votes_after_user == 1
    assert left == 0


# --- the migration ------------------------------------------------------------------------

@pytest.fixture
async def one_revision_back():
    await engine.dispose()
    result = _alembic("downgrade", PREVIOUS_REVISION)
    assert result.returncode == 0, result.stderr
    try:
        yield
    finally:
        await engine.dispose()
        async with engine.begin() as conn:
            for table in ("gamesessions", "playgroups", "boardgames", "users"):
                await conn.execute(text(f"DELETE FROM {table}"))
        result = _alembic("upgrade", "head")
        await engine.dispose()
        assert result.returncode == 0, result.stderr


async def _insert_game(conn) -> str:
    game = str(uuid.uuid4())
    await conn.execute(text(
        "INSERT INTO boardgames (id, canonical_name, normalized_name, genres, categories, metadata_sources, created_at) "
        "VALUES (:g, 'Catan', 'catan', '{}', '{}', '[]'::jsonb, now())"
    ), {"g": game})
    return game


async def _legacy_session(conn, owner: str, date_poll: dict | None, game_poll: dict | None) -> str:
    session = await _insert_session(conn, await _insert_group(conn, owner), owner)
    await conn.execute(
        text("UPDATE gamesessions SET date_poll = CAST(:d AS jsonb), game_poll = CAST(:g AS jsonb) WHERE id = :s"),
        {"d": json.dumps(date_poll) if date_poll else None, "g": json.dumps(game_poll) if game_poll else None,
         "s": session},
    )
    return session


async def test_upgrade_moves_polls_options_and_votes_and_leaves_out_what_cannot_be_copied(one_revision_back):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        voter = await _insert_user(conn)
        ghost = str(uuid.uuid4())  # a user that no longer exists
        game = await _insert_game(conn)
        expansion = str(uuid.uuid4())
        date_poll_id, day_1, day_2 = (str(uuid.uuid4()) for _ in range(3))
        game_poll_id, game_option, lost_game_option = (str(uuid.uuid4()) for _ in range(3))
        session = await _legacy_session(
            conn, owner,
            date_poll={
                "id": date_poll_id, "poll_type": "date",
                "options": [
                    {"id": day_1, "date": "2029-03-10T00:00:00+00:00", "time": "19:30:00"},
                    {"id": day_2, "date": "2029-03-17T00:00:00+00:00", "time": None},
                ],
                "votes": [
                    {"user_id": owner, "option_id": day_2, "voted_at": "2029-01-01T10:00:00+00:00"},
                    {"user_id": voter, "option_id": day_1, "voted_at": "2029-01-01T11:00:00+00:00"},
                    {"user_id": ghost, "option_id": day_1, "voted_at": "2029-01-01T12:00:00+00:00"},
                    {"user_id": voter, "option_id": str(uuid.uuid4()), "voted_at": "2029-01-01T13:00:00+00:00"},
                ],
            },
            game_poll={
                "id": game_poll_id, "poll_type": "boardgame",
                "options": [
                    {"id": game_option, "boardgame_id": game, "expansion_ids": [expansion]},
                    {"id": lost_game_option, "boardgame_id": str(uuid.uuid4()), "expansion_ids": []},
                ],
                "votes": [
                    {"user_id": voter, "option_id": game_option, "expansion_ids": [expansion],
                     "voted_at": "2029-01-02T10:00:00+00:00"},
                    {"user_id": owner, "option_id": lost_game_option, "expansion_ids": [],
                     "voted_at": "2029-01-02T11:00:00+00:00"},
                ],
            },
        )

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    # counted, no ids: the option of a game not in the catalogue; the votes of the
    # ghost, for an option not in the poll and for the lost option
    assert "1 option(s) and 3 vote(s)" in result.stderr
    async with engine.connect() as conn:
        polls = dict((await conn.execute(text(
            "SELECT poll_type, id::text FROM session_polls WHERE gamesession_id = :s"
        ), {"s": session})).all())
        options = (await conn.execute(text(
            "SELECT o.id::text, o.position, o.option_date, o.option_time, o.boardgame_id::text, o.expansion_ids "
            "FROM poll_options o JOIN session_polls p ON p.id = o.poll_id "
            "WHERE p.gamesession_id = :s ORDER BY p.poll_type DESC, o.position"
        ), {"s": session})).all()
        votes = (await conn.execute(text(
            "SELECT option_id::text, user_id::text, expansion_ids FROM poll_votes ORDER BY voted_at"
        ))).all()
        columns = (await conn.execute(text(
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_name = 'gamesessions' AND column_name IN ('date_poll', 'game_poll')"
        ))).scalar()
    assert polls == {"date": date_poll_id, "boardgame": game_poll_id}  # the ids are kept
    assert [(o[0], o[1]) for o in options] == [(day_1, 0), (day_2, 1), (game_option, 0)]
    assert options[0][2] == datetime(2029, 3, 10, tzinfo=timezone.utc) and options[0][3] == time(19, 30)
    assert options[1][3] is None
    assert options[2][4] == game and [str(e) for e in options[2][5]] == [expansion]
    assert [(v[0], v[1]) for v in votes] == [(day_2, owner), (day_1, voter), (game_option, voter)]
    assert [str(e) for e in votes[2][2]] == [expansion]
    assert columns == 0  # the JSONB columns are gone


async def test_downgrade_gives_back_polls_the_old_code_reads(one_revision_back):
    async with engine.begin() as conn:
        owner = await _insert_user(conn)
        game = await _insert_game(conn)
        expansion = str(uuid.uuid4())
        day, game_option = str(uuid.uuid4()), str(uuid.uuid4())
        session = await _legacy_session(
            conn, owner,
            date_poll={
                "id": str(uuid.uuid4()), "poll_type": "date",
                "options": [{"id": day, "date": "2029-03-10T00:00:00+00:00", "time": "19:30:00"}],
                "votes": [{"user_id": owner, "option_id": day, "voted_at": "2029-01-01T10:00:00+00:00"}],
            },
            game_poll={
                "id": str(uuid.uuid4()), "poll_type": "boardgame",
                "options": [{"id": game_option, "boardgame_id": game, "expansion_ids": [expansion]}],
                "votes": [{"user_id": owner, "option_id": game_option, "expansion_ids": [expansion],
                           "voted_at": "2029-01-01T11:00:00+00:00"}],
            },
        )
        no_polls = await _legacy_session(conn, owner, None, None)
    assert _alembic("upgrade", "head").returncode == 0
    await engine.dispose()

    result = _alembic("downgrade", PREVIOUS_REVISION)
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    async with engine.connect() as conn:
        date_poll, game_poll = (await conn.execute(text(
            "SELECT date_poll, game_poll FROM gamesessions WHERE id = :s"
        ), {"s": session})).one()
        empty = (await conn.execute(text(
            "SELECT date_poll, game_poll FROM gamesessions WHERE id = :s"
        ), {"s": no_polls})).one()
    # what the code before F6-01c reads them with
    dates = DatePollDb.model_validate(date_poll)
    games = GamePollDb.model_validate(game_poll)
    assert [(str(o.id), o.date, o.time) for o in dates.options] == [
        (day, datetime(2029, 3, 10, tzinfo=timezone.utc), time(19, 30))
    ]
    assert [(str(v.user_id), str(v.option_id)) for v in dates.votes] == [(owner, day)]
    assert [(str(o.boardgame_id), [str(e) for e in o.expansion_ids]) for o in games.options] == [(game, [expansion])]
    assert [str(e) for e in games.votes[0].expansion_ids] == [expansion]
    assert tuple(empty) == (None, None)
