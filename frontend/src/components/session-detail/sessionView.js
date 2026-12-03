// What the session detail page derives from its state (F5-04): who the
// user is in this session, what they can do, and what the date calendar draws.
import { isSameDay, startOfDay } from 'date-fns';
import { cn } from '../../lib/utils';

export const computeTopOptionIds = (poll) => {
  if (!poll) return new Set();
  const counts = {};
  for (const v of poll.votes || []) {
    counts[v.option_id] = (counts[v.option_id] || 0) + 1;
  }
  const ids = Object.keys(counts);
  if (ids.length === 0) return new Set((poll.options || []).map(o => o.id));
  const max = Math.max(...ids.map(id => counts[id]));
  return new Set(ids.filter(id => counts[id] === max));
};

export const deriveSessionView = ({ dateEditMode, group, participants, pendingAddDates, pendingRemoveDateIds, selectedDateOptions, selectedGameOptions, session, user, voting }) => {
  const currentParticipant = participants.find(p => p.user_id === user?.id);
  const isCreator = session.created_by === user?.id;
  const isAdmin = group?.members?.find(m => m.user_id === user?.id)?.role === 'admin';
  const canVote = session.status === 'voting' && currentParticipant?.status === 'accepted';
  const canWithdraw = !isCreator && currentParticipant?.status === 'accepted' && session.status !== 'closed' && session.status !== 'cancelled';
  const acceptedCount = participants.filter(p => p.status === 'accepted').length;

  const canSubmit = canVote && (
    (!session.date_poll || selectedDateOptions.size > 0) &&
    (!session.game_poll || selectedGameOptions.size > 0)
  );


  const tiedDateIds = computeTopOptionIds(session.date_poll);
  const tiedGameIds = computeTopOptionIds(session.game_poll);
  const hasTieOnDate = session.date_poll && tiedDateIds.size > 1;
  const hasTieOnGame = session.game_poll && tiedGameIds.size > 1;
  const canForceClose = isAdmin && (session.status === 'voting' || session.status === 'tie_break');
  const canCancel = session.status !== 'cancelled' && (isAdmin || (isCreator && session.status !== 'closed'));

  // ---- Date poll calendar helpers ----
  const pollOptions = session.date_poll?.options ?? [];
  const pollDates = pollOptions.map(o => new Date(o.date));
  const votedDates = pollOptions.filter(o => selectedDateOptions.has(o.id)).map(o => new Date(o.date));

  const calendarDefaultMonth = pollDates.length > 0
    ? pollDates.reduce((min, d) => d < min ? d : min, pollDates[0])
    : undefined;

  // Voted poll dates that are also pending removal
  const pendingRemoveDates = pollOptions
    .filter(o => pendingRemoveDateIds.has(o.id))
    .map(o => new Date(o.date));

  // Build calendar modifiers based on mode
  const calendarModifiers = dateEditMode ? {
    // Existing poll dates not queued for removal
    pollKeep: pollDates.filter(d => !pendingRemoveDates.some(r => isSameDay(r, d))),
    // Existing poll dates queued for removal
    pollRemove: pendingRemoveDates,
    // New dates pending addition
    pendingAdd: pendingAddDates,
  } : {
    // Poll dates user has NOT voted for yet
    pollUnvoted: pollDates.filter(d => !votedDates.some(v => isSameDay(v, d))),
    // Poll dates user HAS voted for
    pollVoted: votedDates,
  };

  const calendarModifierClassNames = dateEditMode ? {
    pollKeep: cn(
      'rounded-md ring-2 ring-inset ring-primary/60 font-bold text-primary',
      'cursor-pointer hover:ring-primary hover:bg-primary/10'
    ),
    pollRemove: 'rounded-md !bg-destructive/20 !text-destructive ring-2 ring-inset ring-destructive/50 font-bold line-through cursor-pointer',
    pendingAdd: 'rounded-md !bg-emerald-500/20 !text-emerald-500 ring-2 ring-inset ring-emerald-500/60 font-bold cursor-pointer',
  } : {
    pollUnvoted: cn(
      'rounded-md ring-2 ring-inset ring-primary/60 font-bold text-primary',
      canVote && 'cursor-pointer hover:ring-primary hover:bg-primary/10'
    ),
    pollVoted: 'rounded-md !bg-primary !text-primary-foreground font-bold cursor-pointer hover:!bg-primary/90',
  };

  // Vote count per poll day — drives the count chip rendered in DayContent.
  const dateVoteCountByDayKey = (() => {
    const m = new Map();
    const votes = session.date_poll?.votes ?? [];
    for (const option of pollOptions) {
      const count = votes.filter(v => v.option_id === option.id).length;
      if (count > 0) {
        m.set(startOfDay(new Date(option.date)).getTime(), count);
      }
    }
    return m;
  })();

  const calendarDisabled = (date) => {
    if (dateEditMode && isAdmin) {
      // In edit mode: disable poll dates that already have votes (can't remove them)
      const option = pollOptions.find(o => isSameDay(new Date(o.date), date));
      if (option) {
        const voteCount = (session.date_poll?.votes ?? []).filter(v => v.option_id === option.id).length;
        return voteCount > 0;
      }
      return false; // all other dates are clickable to add
    }
    return !pollDates.some(pd => isSameDay(pd, date));
  };

  const pendingChangeCount = pendingAddDates.length + pendingRemoveDateIds.size;

  return {
    currentParticipant,
    isCreator,
    isAdmin,
    canVote,
    canWithdraw,
    acceptedCount,
    canSubmit,
    tiedDateIds,
    tiedGameIds,
    hasTieOnDate,
    hasTieOnGame,
    canForceClose,
    canCancel,
    pollOptions,
    pollDates,
    votedDates,
    calendarDefaultMonth,
    pendingRemoveDates,
    calendarModifiers,
    calendarModifierClassNames,
    dateVoteCountByDayKey,
    calendarDisabled,
    pendingChangeCount,
  };
};
