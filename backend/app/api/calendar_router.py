"""ICS calendar feed — one feed URL per user, aggregating every group.

URL: GET /api/calendars/feed.ics?token=<calendar_token>

The token authenticates the request in place of a session cookie because
calendar clients (Google Calendar, Apple Calendar, Outlook) do not send
cookies or Authorization headers when polling a subscribed feed.

Sessions included come from every group the user is a member of:
  - CLOSED    → VEVENT, STATUS:CONFIRMED
  - VOTING    → VEVENT, STATUS:TENTATIVE  (provisional, not yet finalised)
  - PROPOSED  → VEVENT, STATUS:TENTATIVE
  - CANCELLED → VEVENT, STATUS:CANCELLED

Only sessions where the requesting user is an ACCEPTED or PENDING participant
are included.  DECLINED sessions are excluded.

webcal:// URL:  replace "https" / "http" with "webcal" in the feed URL —
most calendar apps handle the redirect transparently.
"""

from datetime import datetime, timedelta, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app.config import APP_URL
from app.dependencies import (
    get_boardgames_repository,
    get_gamesessions_repository,
    get_playgroups_repository,
    get_user_repository,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.models.boardgame_repo import BoardGameFilter
from app.repositories.models.game_session_repo import (
    GameSessionFilter,
    GameSessionParticipantState,
    GameSessionState,
)

calendar_router = APIRouter(prefix="/calendars", tags=["calendars"])

logger = logging.getLogger(__name__)

_PRODID = "-//BoardGameHub//Board Game Session Calendar//EN"
_CAL_NAME = "BoardGameHub — Sessions"

# Per-user session cap across all groups — protects the feed from
# unbounded growth when a user belongs to many active groups.
_MAX_SESSIONS = 1000
_MAX_GROUPS = 200


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_ics_dt(dt: datetime) -> str:
    """Format a datetime as an iCalendar UTC timestamp."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_utc = dt.astimezone(timezone.utc)
    return dt_utc.strftime("%Y%m%dT%H%M%SZ")


def _escape(text: str) -> str:
    """Escape special characters in iCalendar text values."""
    return (
        text
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """Fold long lines at 75 octets as required by RFC 5545."""
    result = []
    encoded = line.encode("utf-8")
    while len(encoded) > 75:
        result.append(encoded[:75].decode("utf-8", errors="ignore"))
        encoded = b" " + encoded[75:]
    result.append(encoded.decode("utf-8"))
    return "\r\n".join(result)


def _build_vevent(
    uid: str,
    summary: str,
    status: str,          # CONFIRMED | TENTATIVE | CANCELLED
    dtstart: datetime,
    dtend: datetime,
    description: str = "",
    location: str = "",
    url: str = "",
    dtstamp: datetime | None = None,
) -> str:
    dtstamp = dtstamp or _utc_now()
    lines = [
        "BEGIN:VEVENT",
        _fold(f"UID:{uid}"),
        _fold(f"DTSTAMP:{_to_ics_dt(dtstamp)}"),
        _fold(f"DTSTART:{_to_ics_dt(dtstart)}"),
        _fold(f"DTEND:{_to_ics_dt(dtend)}"),
        _fold(f"SUMMARY:{_escape(summary)}"),
        f"STATUS:{status}",
    ]
    if description:
        lines.append(_fold(f"DESCRIPTION:{_escape(description)}"))
    if location:
        lines.append(_fold(f"LOCATION:{_escape(location)}"))
    if url:
        # RFC 5545 URL property — NOT escaped (it's a URI type, not TEXT)
        lines.append(_fold(f"URL:{url}"))
    lines.append("END:VEVENT")
    return "\r\n".join(lines)


@calendar_router.get("/feed.ics")
async def get_user_calendar(
    token: str = Query(..., description="User calendar token"),
    users_repo: UserRepository = Depends(get_user_repository),
    playgroups_repo: PlaygroupRepository = Depends(get_playgroups_repository),
    gamesessions_repo: GameSessionsRepository = Depends(get_gamesessions_repository),
    boardgames_repo: BoardgamesRepository = Depends(get_boardgames_repository),
):
    user = await users_repo.get_by_calendar_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid calendar token")

    groups = await playgroups_repo.get_user_playgroups(user.id, limit=_MAX_GROUPS)

    dtstamp = _utc_now()
    vevents: list[str] = []
    seen_session_ids: set = set()
    game_name_cache: dict = {}

    for group in groups:
        if len(vevents) >= _MAX_SESSIONS:
            break

        filters = GameSessionFilter(
            user_id=user.id,
            group_id=group.id,
            include_closed=True,
        )
        sessions = await gamesessions_repo.find_all(filters, limit=500)

        # the names of the games of this group's sessions, in one query
        # instead of one for each session (F4-08)
        wanted = {
            gid
            for s in sessions
            for gid in (s.final_boardgame_id or s.fixed_boardgame_id,)
            if gid and gid not in game_name_cache
        }
        if wanted:
            try:
                games = await boardgames_repo.find_all(
                    BoardGameFilter(game_ids=list(wanted)), len(wanted)
                )
                for game in games:
                    game_name_cache[game.id] = game.canonical_name
            except Exception:
                # the events are still listed, without the game names
                logger.exception("ICS feed: games not loaded")
            for gid in wanted:
                game_name_cache.setdefault(gid, None)

        for s in sessions:
            if s.id in seen_session_ids:
                continue
            seen_session_ids.add(s.id)

            participant = next((p for p in s.participants if p.user_id == user.id), None)
            if not participant:
                continue
            if participant.status == GameSessionParticipantState.DECLINED:
                continue

            # Determine event start time
            event_dt: datetime | None
            if s.status == GameSessionState.CLOSED and s.final_date:
                event_dt = s.final_date
                ics_status = "CONFIRMED"
            elif s.status == GameSessionState.CANCELLED:
                event_dt = s.fixed_date or (
                    min(o.date for o in s.date_poll.options)
                    if s.date_poll and s.date_poll.options else None
                )
                ics_status = "CANCELLED"
            else:
                event_dt = s.fixed_date or (
                    min(o.date for o in s.date_poll.options)
                    if s.date_poll and s.date_poll.options else None
                )
                ics_status = "TENTATIVE"

            if event_dt is None:
                continue

            if event_dt.tzinfo is None:
                event_dt = event_dt.replace(tzinfo=timezone.utc)

            game_id = s.final_boardgame_id or s.fixed_boardgame_id
            game_name = game_name_cache.get(game_id) if game_id else None

            summary_text = group.name
            if game_name:
                summary_text += f" — {game_name}"
            elif s.status not in (GameSessionState.CLOSED,):
                summary_text += " — Game Session (TBD)"

            session_url = f"{APP_URL}/sessions/{s.id}" if APP_URL else ""

            description_parts = [f"Group: {group.name}"]
            if game_name:
                description_parts.append(f"Game: {game_name}")
            description_parts.append(f"Status: {s.status.value.capitalize()}")
            accepted = [p for p in s.participants if p.status == GameSessionParticipantState.ACCEPTED]
            description_parts.append(f"Players: {len(accepted)}")
            if session_url:
                description_parts.append(f"Open in BoardGameHub: {session_url}")
            description_text = "\n".join(description_parts)

            dtend = event_dt + timedelta(hours=3)
            uid = f"session-{s.id}@bgg-test-ai"

            vevents.append(_build_vevent(
                uid=uid,
                summary=summary_text,
                status=ics_status,
                dtstart=event_dt,
                dtend=dtend,
                description=description_text,
                url=session_url,
                dtstamp=dtstamp,
            ))

            if len(vevents) >= _MAX_SESSIONS:
                break

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        _fold(f"PRODID:{_PRODID}"),
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        _fold(f"X-WR-CALNAME:{_escape(_CAL_NAME)}"),
        "X-WR-TIMEZONE:UTC",
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        _fold("X-PUBLISHED-TTL:PT1H"),
    ]
    lines.extend(vevents)
    lines.append("END:VCALENDAR")

    ics_body = "\r\n".join(lines) + "\r\n"

    return Response(
        content=ics_body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="BoardGameHub.ics"',
            "Cache-Control": "no-cache, no-store",
        },
    )
