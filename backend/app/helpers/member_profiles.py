"""Responses with the profile of the people in them (F4-08).

Group members and session participants are stored as user ids. The frontend
used to ask `GET /users/{id}` for each of them (one request per person, per
page). Here the profiles of everyone in a response are read in one query and
put next to the ids: nickname, avatar and the colour to draw.
"""
import uuid
from typing import Iterable

from fastapi import HTTPException

from app.models.gamesession import GameSessionResponse
from app.models.playgroup import PlayGroupResponse
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.game_session_repo import GameSessionDb
from app.repositories.models.playgroup_repo import PlayGroupDb
from app.repositories.models.user_repo import UserDb


def _color(group_color: str | None, user: UserDb | None) -> str | None:
    """The colour of the group wins; the user's global one is the fallback."""
    return group_color or (user.preferred_color if user else None)


def _member_color_map(group: PlayGroupDb | None) -> dict[uuid.UUID, str | None]:
    return {m.user_id: m.preferred_color for m in group.members} if group else {}


async def group_responses(
    groups: Iterable[PlayGroupDb], users_repo: UserRepository
) -> list[PlayGroupResponse]:
    """The groups as responses, with every member's profile (one query)."""
    groups = list(groups)
    users = await users_repo.get_by_ids({m.user_id for g in groups for m in g.members})
    responses = []
    for group in groups:
        response = PlayGroupResponse.model_validate(group)
        for member in response.members:
            user = users.get(member.user_id)
            member.nickname = user.nickname if user else None
            member.avatar_url = user.avatar_url if user else None
            member.color = _color(member.preferred_color, user)
        responses.append(response)
    return responses


async def group_response(
    group: PlayGroupDb | None, users_repo: UserRepository
) -> PlayGroupResponse:
    """For the group just read back after a change: if it is gone, 404."""
    if group is None:
        raise HTTPException(status_code=404, detail="PlayGroup not found")
    return (await group_responses([group], users_repo))[0]


async def session_responses(
    sessions: Iterable[GameSessionDb],
    users_repo: UserRepository,
    playgroups_repo: PlaygroupRepository,
) -> list[GameSessionResponse]:
    """The sessions as responses, with every participant's profile: users in
    one query, one read for each distinct group (for the group colours)."""
    sessions = list(sessions)
    users = await users_repo.get_by_ids({p.user_id for s in sessions for p in s.participants})
    group_colors: dict[uuid.UUID, dict[uuid.UUID, str | None]] = {}
    for group_id in {s.play_group_id for s in sessions}:
        group_colors[group_id] = _member_color_map(await playgroups_repo.get_by_id(group_id))

    responses = []
    for session in sessions:
        response = GameSessionResponse.model_validate(session)
        colors = group_colors[session.play_group_id]
        for participant in response.participants:
            user = users.get(participant.user_id)
            participant.nickname = user.nickname if user else None
            participant.avatar_url = user.avatar_url if user else None
            participant.color = _color(colors.get(participant.user_id), user)
        responses.append(response)
    return responses


async def session_response(
    session: GameSessionDb | None,
    users_repo: UserRepository,
    playgroups_repo: PlaygroupRepository,
) -> GameSessionResponse:
    """For the session just read back after a change: if it is gone, 404."""
    if session is None:
        raise HTTPException(status_code=404, detail="GameSession not found")
    return (await session_responses([session], users_repo, playgroups_repo))[0]
