"""
ICS calendar feed — one feed URL per user per group.

URL: GET /api/calendars/{group_id}/feed.ics?token=<calendar_token>

The token authenticates the request in place of a session cookie because
calendar clients (Google Calendar, Apple Calendar, Outlook) do not send
cookies or Authorization headers when polling a subscribed feed.

Sessions included:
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
import uuid

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.config import API_URL
from app.dependencies import (
    get_gamesessions_repository,
    get_playgroups_repository,
    get_user_repository,
    get_boardgames_repository,
)
from app.repositories.models.game_session_repo import (
    GameSessionFilter,
    GameSessionParticipantState,
    GameSessionState,
)

calendar_router = APIRouter(prefix="/calendars", tags=["calendars"])

_PRODID = "-//BggTestAi//Board Game Session Calendar//EN"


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
    lines.append("END:VEVENT")
    return "\r\n".join(lines)


@calendar_router.get("/{group_id}/feed.ics")
async def get_group_calendar(
    group_id: uuid.UUID,
    token: str = Query(..., description="User calendar token"),
):
    users_repo = get_user_repository()
    user = await users_repo.get_by_calendar_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid calendar token")

    playgroups_repo = get_playgroups_repository()
    group = await playgroups_repo.get_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    # Ensure user is a member
    if not any(m.user_id == user.id for m in group.members):
        raise HTTPException(status_code=403, detail="Not a member of this group")

    gamesessions_repo = get_gamesessions_repository()
    boardgames_repo = get_boardgames_repository()

    filters = GameSessionFilter(
        user_id=user.id,
        group_id=group_id,
        include_closed=True,
    )
    sessions = await gamesessions_repo.find_all(filters, limit=500)

    dtstamp = _utc_now()
    vevents: list[str] = []

    for s in sessions:
        # Only include sessions where this user is accepted or pending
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
            # Use fixed_date or first poll option as anchor
            event_dt = s.fixed_date or (
                min(o.date for o in s.date_poll.options) if s.date_poll and s.date_poll.options else None
            )
            ics_status = "CANCELLED"
        else:
            # VOTING or PROPOSED — use fixed date or earliest poll option
            event_dt = s.fixed_date or (
                min(o.date for o in s.date_poll.options) if s.date_poll and s.date_poll.options else None
            )
            ics_status = "TENTATIVE"

        if event_dt is None:
            continue  # no usable date at all, skip

        if event_dt.tzinfo is None:
            event_dt = event_dt.replace(tzinfo=timezone.utc)

        # Determine game name for summary/description
        game_name: str | None = None
        game_id = s.final_boardgame_id or s.fixed_boardgame_id
        if game_id:
            try:
                game = await boardgames_repo.get_by_id(game_id)
                if game:
                    game_name = game.canonical_name
            except Exception:
                pass

        summary_text = group.name
        if game_name:
            summary_text += f" — {game_name}"
        elif s.status not in (GameSessionState.CLOSED,):
            summary_text += " — Game Session (TBD)"

        description_parts = [f"Group: {group.name}"]
        if game_name:
            description_parts.append(f"Game: {game_name}")
        description_parts.append(f"Status: {s.status.value.capitalize()}")
        accepted = [p for p in s.participants if p.status == GameSessionParticipantState.ACCEPTED]
        description_parts.append(f"Players: {len(accepted)}")
        description_text = "\n".join(description_parts)

        # Default duration: 3 hours
        dtend = event_dt + timedelta(hours=3)

        uid = f"session-{s.id}@bgg-test-ai"

        vevents.append(_build_vevent(
            uid=uid,
            summary=summary_text,
            status=ics_status,
            dtstart=event_dt,
            dtend=dtend,
            description=description_text,
            dtstamp=dtstamp,
        ))

    # Assemble the VCALENDAR
    cal_name = _escape(f"{group.name} — Board Game Sessions")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        _fold(f"PRODID:{_PRODID}"),
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        _fold(f"X-WR-CALNAME:{cal_name}"),
        "X-WR-TIMEZONE:UTC",
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        _fold(f"X-PUBLISHED-TTL:PT1H"),
    ]
    lines.extend(vevents)
    lines.append("END:VCALENDAR")

    ics_body = "\r\n".join(lines) + "\r\n"

    return Response(
        content=ics_body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{group.name}.ics"',
            "Cache-Control": "no-cache, no-store",
        },
    )
