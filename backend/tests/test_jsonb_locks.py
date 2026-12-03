"""Locks on the JSONB read-modify-write methods (F4-02).

Participants, poll options and library games are JSONB columns (the members
and invitations of the groups are tables since F6-01a): a method reads the whole value, changes it in Python and writes it
back. Two requests doing this on the same row at the same time used to lose
one of the changes. Every such method now takes the row lock
(SELECT ... FOR UPDATE) and works on the locked content.

Two kinds of test:

- *stale copy*: the request's session already holds the row (read earlier in
  the request) while another request commits a change. The method must apply
  its change on top of the committed one;
- *serialised*: a second writer waits for the first one's transaction.
"""
import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from app.db import get_db_session
from app.orm_models.game_session import GameSessionTable
from app.orm_models.playgroup import PlayGroupTable
from app.orm_models.user_library import UserLibraryTable
from app.repositories.models.game_session_repo import DateOptionDb
from app.repositories.models.playgroup_repo import (
    PlayGroupInvitationDb,
    PlayGroupMemberDb,
    PlayGroupMemberRole,
)
from app.repositories.postgresqldb.postgres_gamesessions_repository import (
    PostgresGameSessionsRepository,
)
from app.repositories.postgresqldb.postgres_playgroups_repository import (
    PostgresPlaygroupRepository,
)
from app.repositories.postgresqldb.postgres_user_libraries_repository import (
    PostgresUserLibrariesRepository,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _member(user_id: str) -> PlayGroupMemberDb:
    return PlayGroupMemberDb(
        user_id=uuid.UUID(user_id), role=PlayGroupMemberRole.ROLE_MEMBER, joined_at=_now()
    )


def _invitation(code: str, created_by: str) -> PlayGroupInvitationDb:
    return PlayGroupInvitationDb(
        id=uuid.uuid4(), code=code, created_by=uuid.UUID(created_by), created_at=_now()
    )


def _day(offset: int) -> datetime:
    return _now() + timedelta(days=offset)


async def _group_state(group_id: uuid.UUID):
    group = await PostgresPlaygroupRepository().get_by_id(group_id)
    assert group is not None
    return group


# ---------------------------------------------------------------------------
# Playgroups: stale copy
# ---------------------------------------------------------------------------

async def test_group_member_added_while_the_request_holds_an_old_copy(
    client, make_user, make_group
):
    admin, alice, bob, carol = [await make_user() for _ in range(4)]
    group = await make_group(admin, alice)
    group_id = uuid.UUID(group["id"])

    async with get_db_session() as db:
        cached = await db.get(PlayGroupTable, group_id)  # kept alive on purpose
        assert cached is not None
        # another request adds Bob and commits
        await PostgresPlaygroupRepository().add_member_direct(group_id, _member(bob.id))
        await PostgresPlaygroupRepository(db).add_member_direct(group_id, _member(carol.id))

    members = {str(m.user_id) for m in (await _group_state(group_id)).members}
    assert members == {admin.id, alice.id, bob.id, carol.id}


async def test_group_invitation_added_while_the_request_holds_an_old_copy(
    client, make_user, make_group
):
    admin = await make_user()
    group = await make_group(admin)
    group_id = uuid.UUID(group["id"])

    async with get_db_session() as db:
        cached = await db.get(PlayGroupTable, group_id)
        assert cached is not None
        await PostgresPlaygroupRepository().add_invitation(group_id, _invitation("CODE-A", admin.id))
        await PostgresPlaygroupRepository(db).add_invitation(group_id, _invitation("CODE-B", admin.id))

    codes = {i.code for i in (await _group_state(group_id)).invitations}
    assert codes == {"CODE-A", "CODE-B"}


async def test_group_member_removed_while_the_request_holds_an_old_copy(
    client, make_user, make_group
):
    admin, alice, bob = [await make_user() for _ in range(3)]
    group = await make_group(admin, alice, bob)
    group_id = uuid.UUID(group["id"])

    async with get_db_session() as db:
        cached = await db.get(PlayGroupTable, group_id)
        assert cached is not None
        await PostgresPlaygroupRepository().remove_playgroups_member(group_id, uuid.UUID(alice.id))
        await PostgresPlaygroupRepository(db).update_member_color(
            group_id, uuid.UUID(bob.id), "#112233"
        )

    members = {str(m.user_id): m for m in (await _group_state(group_id)).members}
    assert set(members) == {admin.id, bob.id}  # Alice stays removed
    assert members[bob.id].preferred_color == "#112233"


async def test_invitation_used_while_the_request_holds_an_old_copy(
    client, make_user, make_group
):
    """Accepting an invitation marks it used and adds the member: on an old
    copy it would also bring back an invitation already used by someone else."""
    admin, alice, bob = [await make_user() for _ in range(3)]
    group = await make_group(admin)
    group_id = uuid.UUID(group["id"])
    repo = PostgresPlaygroupRepository()
    await repo.add_invitation(group_id, _invitation("CODE-A", admin.id))
    await repo.add_invitation(group_id, _invitation("CODE-B", admin.id))

    async with get_db_session() as db:
        cached = await db.get(PlayGroupTable, group_id)
        assert cached is not None
        await PostgresPlaygroupRepository().add_playgroups_member(
            group_id, "CODE-A", _member(alice.id), uuid.UUID(alice.id)
        )
        await PostgresPlaygroupRepository(db).add_playgroups_member(
            group_id, "CODE-B", _member(bob.id), uuid.UUID(bob.id)
        )

    state = await _group_state(group_id)
    assert {str(m.user_id) for m in state.members} == {admin.id, alice.id, bob.id}
    assert {i.code: str(i.used_by) for i in state.invitations if i.used} == {
        "CODE-A": alice.id,
        "CODE-B": bob.id,
    }


# ---------------------------------------------------------------------------
# Playgroups: serialised
# ---------------------------------------------------------------------------

async def test_second_group_writer_waits_for_the_first_transaction(
    client, make_user, make_group
):
    admin, alice, bob = [await make_user() for _ in range(3)]
    group = await make_group(admin)
    group_id = uuid.UUID(group["id"])

    async with get_db_session() as db:
        await PostgresPlaygroupRepository(db).add_member_direct(group_id, _member(alice.id))
        # The first transaction is still open and holds the row lock.
        second = asyncio.create_task(
            PostgresPlaygroupRepository().add_member_direct(group_id, _member(bob.id))
        )
        await asyncio.sleep(0.5)
        assert not second.done(), "the second writer did not wait for the lock"

    await asyncio.wait_for(second, timeout=10)
    members = {str(m.user_id) for m in (await _group_state(group_id)).members}
    assert members == {admin.id, alice.id, bob.id}


# ---------------------------------------------------------------------------
# Game sessions
# ---------------------------------------------------------------------------

async def test_session_option_added_while_the_request_holds_an_old_copy(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    group = await make_group(admin)
    session = await make_session(
        admin, group,
        date_selection_type="poll",
        date_options=[{"date": _day(3).isoformat()}, {"date": _day(4).isoformat()}],
    )
    session_id = uuid.UUID(session["id"])

    async with get_db_session() as db:
        cached = await db.get(GameSessionTable, session_id)
        assert cached is not None
        await PostgresGameSessionsRepository().add_date_poll_option(
            session_id, DateOptionDb(id=uuid.uuid4(), date=_day(5))
        )
        await PostgresGameSessionsRepository(db).add_date_poll_option(
            session_id, DateOptionDb(id=uuid.uuid4(), date=_day(6))
        )

    stored = await PostgresGameSessionsRepository().get_by_id(session_id)
    assert stored is not None and stored.date_poll is not None
    assert len(stored.date_poll.options) == 4


async def test_second_session_writer_waits_for_the_first_transaction(
    client, make_user, make_group, make_session
):
    admin, alice = await make_user(), await make_user()
    group = await make_group(admin, alice)
    session = await make_session(
        admin, group,
        date_selection_type="poll",
        date_options=[{"date": _day(3).isoformat()}, {"date": _day(4).isoformat()}],
    )
    session_id = uuid.UUID(session["id"])

    async with get_db_session() as db:
        await PostgresGameSessionsRepository(db).add_date_poll_option(
            session_id, DateOptionDb(id=uuid.uuid4(), date=_day(5))
        )
        second = asyncio.create_task(
            PostgresGameSessionsRepository().add_date_poll_option(
                session_id, DateOptionDb(id=uuid.uuid4(), date=_day(6))
            )
        )
        await asyncio.sleep(0.5)
        assert not second.done(), "the second writer did not wait for the lock"

    await asyncio.wait_for(second, timeout=10)
    stored = await PostgresGameSessionsRepository().get_by_id(session_id)
    assert stored is not None and stored.date_poll is not None
    assert len(stored.date_poll.options) == 4


# ---------------------------------------------------------------------------
# Libraries
# ---------------------------------------------------------------------------

async def test_library_game_removed_while_the_request_holds_an_old_copy(
    client, make_user, make_boardgame
):
    owner = await make_user()
    owner_id = uuid.UUID(owner.id)
    game_a, game_b = await make_boardgame(owner), await make_boardgame(owner)

    async with get_db_session() as db:
        cached = await db.get(UserLibraryTable, owner_id)
        assert cached is not None
        await PostgresUserLibrariesRepository().remove_boardgame(owner_id, uuid.UUID(game_a["id"]))
        await PostgresUserLibrariesRepository(db).remove_boardgame(owner_id, uuid.UUID(game_b["id"]))

    library = await PostgresUserLibrariesRepository().get_by_user_id(owner_id)
    assert library is not None and library.games == []
