"""Authorization matrix for playgroups and gamesessions (F2-04).

Roles:
- outsider: authenticated, not in the group;
- member:   plain group member, accepted participant of the session;
- admin:    group admin, creator of the session.

Every case runs on a fresh world so destructive actions (delete, leave,
cancel) cannot leak into other cases. Business rules beyond "who may call
it" are covered by the per-feature test files.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable

import pytest


def _day(offset: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat()


@dataclass
class World:
    admin: Any
    member: Any
    other: Any  # second plain member, pending in the session (keeps it VOTING)
    outsider: Any
    group: dict
    session: dict
    game_id: str

    @property
    def gid(self) -> str:
        return self.group["id"]

    @property
    def sid(self) -> str:
        return self.session["id"]

    @property
    def date_option(self) -> str:
        return self.session["date_poll"]["options"][0]["id"]

    @property
    def game_option(self) -> str:
        return self.session["game_poll"]["options"][0]["id"]


@pytest.fixture
async def world(client, make_user, make_group, make_session, make_boardgame) -> World:
    admin = await make_user()
    member = await make_user()
    other = await make_user()
    outsider = await make_user()
    group = await make_group(admin, member, other)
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
    response = await client.post(
        f"/api/gamesessions/{session['id']}/respond",
        json={"status": "accepted"}, headers=member.headers,
    )
    assert response.status_code == 200, response.text
    return World(admin, member, other, outsider, group, session, game_a["id"])


Action = Callable[[Any, World, Any], Awaitable[Any]]

# name -> (action, expected status for outsider, member, admin)
CASES: dict[str, tuple[Action, int, int, int]] = {
    # ---------------- playgroups ----------------
    "group.get": (
        lambda c, w, u: c.get(f"/api/playgroups/{w.gid}", headers=u.headers),
        403, 200, 200,
    ),
    "group.rename": (
        lambda c, w, u: c.patch(f"/api/playgroups/{w.gid}", json={"name": "Renamed"}, headers=u.headers),
        403, 403, 200,
    ),
    "group.create_invitation": (
        lambda c, w, u: c.post(f"/api/playgroups/{w.gid}/invitations", headers=u.headers),
        403, 403, 200,
    ),
    "group.remove_member": (
        lambda c, w, u: c.delete(f"/api/playgroups/{w.gid}/members/{w.other.id}", headers=u.headers),
        403, 403, 200,
    ),
    "group.promote_member": (
        lambda c, w, u: c.patch(f"/api/playgroups/{w.gid}/members/{w.other.id}/promote", headers=u.headers),
        403, 403, 200,
    ),
    "group.direct_invite": (
        lambda c, w, u: c.post(
            f"/api/playgroups/{w.gid}/direct-invite", json={"identifier": "nobody-here"}, headers=u.headers
        ),
        403, 403, 200,
    ),
    "group.update_my_color": (
        lambda c, w, u: c.patch(
            f"/api/playgroups/{w.gid}/members/me/color", json={"preferred_color": "#3b82f6"}, headers=u.headers
        ),
        403, 200, 200,
    ),
    # the last admin cannot leave while other members remain -> 400
    "group.leave": (
        lambda c, w, u: c.post(f"/api/playgroups/{w.gid}/leave", headers=u.headers),
        403, 200, 400,
    ),
    "group.delete": (
        lambda c, w, u: c.delete(f"/api/playgroups/{w.gid}", headers=u.headers),
        403, 403, 200,
    ),
    "group.available_games": (
        lambda c, w, u: c.get(f"/api/gamesessions/available-games/{w.gid}", headers=u.headers),
        403, 200, 200,
    ),
    "session.create": (
        lambda c, w, u: c.post(
            "/api/gamesessions/",
            json={
                "play_group_id": w.gid,
                "date_selection_type": "fixed", "fixed_date": _day(2),
                "game_selection_type": "fixed", "fixed_boardgame_id": w.game_id,
            },
            headers=u.headers,
        ),
        403, 200, 200,
    ),
    # ---------------- gamesessions ----------------
    "session.get": (
        lambda c, w, u: c.get(f"/api/gamesessions/{w.sid}", headers=u.headers),
        403, 200, 200,
    ),
    "session.respond": (
        lambda c, w, u: c.post(
            f"/api/gamesessions/{w.sid}/respond", json={"status": "accepted"}, headers=u.headers
        ),
        403, 200, 200,
    ),
    "session.vote_date": (
        lambda c, w, u: c.post(
            f"/api/gamesessions/{w.sid}/vote/date", json={"option_ids": [w.date_option]}, headers=u.headers
        ),
        403, 200, 200,
    ),
    "session.vote_game": (
        lambda c, w, u: c.post(
            f"/api/gamesessions/{w.sid}/vote/game", json={"option_ids": [w.game_option]}, headers=u.headers
        ),
        403, 200, 200,
    ),
    "session.add_date_option": (
        lambda c, w, u: c.post(
            f"/api/gamesessions/{w.sid}/poll/date/options", json={"date": _day(5)}, headers=u.headers
        ),
        403, 403, 200,
    ),
    "session.remove_date_option": (
        lambda c, w, u: c.delete(
            f"/api/gamesessions/{w.sid}/poll/date/options/{w.date_option}", headers=u.headers
        ),
        403, 403, 200,
    ),
    "session.add_game_option": (
        lambda c, w, u: c.post(
            f"/api/gamesessions/{w.sid}/poll/game/options", json={"boardgame_id": w.game_id}, headers=u.headers
        ),
        403, 403, 200,
    ),
    "session.remove_game_option": (
        lambda c, w, u: c.delete(
            f"/api/gamesessions/{w.sid}/poll/game/options/{w.game_option}", headers=u.headers
        ),
        403, 403, 200,
    ),
    "session.force_close": (
        lambda c, w, u: c.post(
            f"/api/gamesessions/{w.sid}/force-close",
            json={"date_option_id": w.date_option, "boardgame_option_id": w.game_option},
            headers=u.headers,
        ),
        403, 403, 200,
    ),
    # member is not the creator
    "session.cancel": (
        lambda c, w, u: c.patch(f"/api/gamesessions/{w.sid}/cancel", headers=u.headers),
        403, 403, 200,
    ),
}

ROLES = ("outsider", "member", "admin")


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("case", list(CASES))
async def test_authorization_matrix(client, world, case, role):
    action, *expected = CASES[case]
    user = getattr(world, role)

    response = await action(client, world, user)

    assert response.status_code == expected[ROLES.index(role)], response.text


# ---------------------------------------------------------------------------
# Denied calls leave no trace
# ---------------------------------------------------------------------------

async def test_denied_calls_do_not_change_group_or_session(client, world):
    before_group = (await client.get(f"/api/playgroups/{world.gid}", headers=world.admin.headers)).json()
    before_session = (await client.get(f"/api/gamesessions/{world.sid}", headers=world.admin.headers)).json()

    for name, (action, outsider_status, member_status, _) in CASES.items():
        if outsider_status >= 400:
            await action(client, world, world.outsider)
        if member_status >= 400 and name not in ("group.leave",):
            await action(client, world, world.member)

    after_group = (await client.get(f"/api/playgroups/{world.gid}", headers=world.admin.headers)).json()
    after_session = (await client.get(f"/api/gamesessions/{world.sid}", headers=world.admin.headers)).json()
    assert after_group == before_group
    assert after_session == before_session


# ---------------------------------------------------------------------------
# Visibility in lists
# ---------------------------------------------------------------------------

async def test_outsider_does_not_see_the_group_or_its_sessions_in_lists(client, world):
    groups = (await client.get("/api/playgroups/", headers=world.outsider.headers)).json()
    sessions = (await client.get("/api/gamesessions/", headers=world.outsider.headers)).json()

    assert all(g["id"] != world.gid for g in groups)
    assert all(s["id"] != world.sid for s in sessions)


async def test_group_member_not_invited_to_the_session_cannot_see_or_vote(
    client, make_user, make_group, make_session
):
    admin = await make_user()
    invited = await make_user()
    left_out = await make_user()
    group = await make_group(admin, invited, left_out)
    session = await make_session(
        admin, group,
        date_selection_type="poll",
        date_options=[{"date": _day(3)}, {"date": _day(4)}],
        fixed_date=None,
        invited_user_ids=[invited.id],
    )
    option = session["date_poll"]["options"][0]["id"]

    get = await client.get(f"/api/gamesessions/{session['id']}", headers=left_out.headers)
    vote = await client.post(
        f"/api/gamesessions/{session['id']}/vote/date", json={"option_ids": [option]}, headers=left_out.headers
    )
    listed = (await client.get("/api/gamesessions/", headers=left_out.headers)).json()

    assert get.status_code == 403
    assert vote.status_code == 403
    assert all(s["id"] != session["id"] for s in listed)


@pytest.mark.parametrize("how", ["removed", "left"])
@pytest.mark.xfail(
    strict=True,
    reason="F1-19: a user no longer in the group can still open and vote on its "
    "sessions (participant entries are kept; only the list endpoint filters)",
)
async def test_former_member_cannot_act_on_group_sessions(client, world, how):
    if how == "removed":
        response = await client.delete(
            f"/api/playgroups/{world.gid}/members/{world.member.id}", headers=world.admin.headers
        )
    else:
        response = await client.post(f"/api/playgroups/{world.gid}/leave", headers=world.member.headers)
    assert response.status_code == 200, response.text

    get = await client.get(f"/api/gamesessions/{world.sid}", headers=world.member.headers)
    vote = await client.post(
        f"/api/gamesessions/{world.sid}/vote/date",
        json={"option_ids": [world.date_option]}, headers=world.member.headers,
    )

    assert get.status_code == 403
    assert vote.status_code == 403
