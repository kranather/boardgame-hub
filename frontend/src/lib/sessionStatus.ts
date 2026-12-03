// Session statuses, in one place (F5-07): the CSS class of each status badge
// (defined in index.css) and how the session lists are split. They were
// copied in three components and two pages.

import type { SessionStatus, SessionSummary } from './types';

export const STATUS_CLASS: Record<SessionStatus, string> = {
  proposed: 'status-proposed',
  voting: 'status-voting',
  tie_break: 'status-tie_break',
  closed: 'status-closed',
  cancelled: 'status-cancelled',
};

export const statusClass = (status: string) => STATUS_CLASS[status as SessionStatus] || '';

// Still being decided: the game is not settled yet
export const OPEN_STATUSES: string[] = ['proposed', 'voting', 'tie_break'];

/**
 * The three lists of the sessions pages: active (open, or closed and still to
 * be played), closed and already played, cancelled. `isPast(session)` says
 * whether its date is behind us (SessionsCalendarView.isSessionPast).
 */
export const groupSessions = <S extends SessionSummary>(sessions: S[], isPast: (session: S) => boolean) => ({
  active: sessions.filter(
    (s) => OPEN_STATUSES.includes(s.status) || (s.status === 'closed' && !isPast(s))
  ),
  closed: sessions.filter((s) => s.status === 'closed' && isPast(s)),
  cancelled: sessions.filter((s) => s.status === 'cancelled'),
});
