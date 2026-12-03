import { groupSessions, statusClass } from './sessionStatus';

describe('statusClass', () => {
  it('gives the class of every status, and nothing for an unknown one', () => {
    expect(statusClass('voting')).toBe('status-voting');
    expect(statusClass('tie_break')).toBe('status-tie_break');
    expect(statusClass('something')).toBe('');
  });
});

describe('groupSessions', () => {
  const sessions = [
    { id: 'p', status: 'proposed' },
    { id: 'v', status: 'voting' },
    { id: 't', status: 'tie_break' },
    { id: 'future', status: 'closed' },
    { id: 'past', status: 'closed' },
    { id: 'x', status: 'cancelled' },
  ];
  const isPast = (s: { id: string }) => s.id === 'past';

  it('splits active, closed and cancelled as the pages show them', () => {
    const { active, closed, cancelled } = groupSessions(sessions, isPast);

    expect(active.map((s) => s.id)).toEqual(['p', 'v', 't', 'future']);
    expect(closed.map((s) => s.id)).toEqual(['past']);
    expect(cancelled.map((s) => s.id)).toEqual(['x']);
  });
});
