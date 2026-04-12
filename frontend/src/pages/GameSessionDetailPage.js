import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Badge } from '../components/ui/badge';
import { Checkbox } from '../components/ui/checkbox';
import { Label } from '../components/ui/label';
import { Calendar } from '../components/ui/calendar';
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '../components/ui/sheet';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from '../components/ui/alert-dialog';
import { toast } from 'sonner';
import { ArrowLeft, Calendar as CalendarIcon, Dice6, Users, CheckCircle2, XCircle, Clock, Ban, Check, X, Trash2, Plus, LogOut, ChevronDown, Pencil } from 'lucide-react';
import GameRichItem from '../components/GameRichItem';
import { format, isSameDay } from 'date-fns';
import { cn } from '../lib/utils';

export const GameSessionDetailPage = () => {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const { user, api } = useAuth();
  const [session, setSession] = useState(null);
  const [group, setGroup] = useState(null);
  const [participants, setParticipants] = useState([]);
  const [games, setGames] = useState({});
  const [loading, setLoading] = useState(true);
  const [selectedDateOptions, setSelectedDateOptions] = useState(new Set());
  const [selectedGameOptions, setSelectedGameOptions] = useState(new Set());
  const [selectedExpansionVotesByOption, setSelectedExpansionVotesByOption] = useState({});
  const [voting, setVoting] = useState(false);

  // Date poll admin edit mode
  const [dateEditMode, setDateEditMode] = useState(false);
  const [pendingAddDates, setPendingAddDates] = useState([]);
  const [pendingRemoveDateIds, setPendingRemoveDateIds] = useState(new Set());
  const [showDateList, setShowDateList] = useState(false);

  // Admin: add game option
  const [addingGame, setAddingGame] = useState(false);
  const [availableGames, setAvailableGames] = useState([]);
  const [loadingGames, setLoadingGames] = useState(false);

  const fetchSession = async () => {
    try {
      const sessionRes = await api().get(`/gamesessions/${sessionId}`);
      setSession(sessionRes.data);

      const groupRes = await api().get(`/playgroups/${sessionRes.data.play_group_id}`);
      setGroup(groupRes.data);

      const participantDetails = await Promise.all(
        sessionRes.data.participants.map(async (p) => {
          try {
            const userRes = await api().get(`/users/${p.user_id}`);
            return { ...p, ...userRes.data };
          } catch {
            return { ...p, display_name: 'Unknown', nickname: 'unknown' };
          }
        })
      );
      setParticipants(participantDetails);

      const gameIds = [];
      if (sessionRes.data.fixed_boardgame_id) gameIds.push(sessionRes.data.fixed_boardgame_id);
      if (sessionRes.data.fixed_expansion_ids) sessionRes.data.fixed_expansion_ids.forEach(eid => gameIds.push(eid));
      if (sessionRes.data.game_poll?.options) {
        sessionRes.data.game_poll.options.forEach(o => {
          gameIds.push(o.boardgame_id);
          (o.expansion_ids || []).forEach(eid => gameIds.push(eid));
        });
      }
      if (sessionRes.data.final_boardgame_id) gameIds.push(sessionRes.data.final_boardgame_id);

      const uniqueGameIds = [...new Set(gameIds)];
      const gamesMap = {};
      await Promise.all(
        uniqueGameIds.map(async (gid) => {
          try {
            const gameRes = await api().get(`/boardgames/${gid}`);
            gamesMap[gid] = gameRes.data;
          } catch {
            gamesMap[gid] = { canonical_name: 'Unknown Game' };
          }
        })
      );
      setGames(gamesMap);

      const currentUserId = user?.id;
      if (sessionRes.data.date_poll?.votes) {
        const userVotes = sessionRes.data.date_poll.votes.filter(v => v.user_id === currentUserId);
        setSelectedDateOptions(new Set(userVotes.map(v => v.option_id)));
      }
      if (sessionRes.data.game_poll?.votes) {
        const userVotes = sessionRes.data.game_poll.votes.filter(v => v.user_id === currentUserId);
        setSelectedGameOptions(new Set(userVotes.map(v => v.option_id)));
        const expansionVotesInit = {};
        userVotes.forEach(v => {
          if (v.expansion_ids?.length > 0) expansionVotesInit[v.option_id] = new Set(v.expansion_ids);
        });
        setSelectedExpansionVotesByOption(expansionVotesInit);
      }
    } catch (error) {
      toast.error('Failed to load session');
      navigate('/sessions');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSession();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, api]);

  const handleRespond = async (status) => {
    try {
      await api().post(`/gamesessions/${sessionId}/respond`, { status });
      toast.success(status === 'accepted' ? "You're in!" : 'Response recorded');
      fetchSession();
    } catch (error) {
      toast.error('Failed to respond');
    }
  };

  const handleSubmitVotes = async () => {
    setVoting(true);
    try {
      if (session.date_poll && selectedDateOptions.size > 0) {
        await api().post(`/gamesessions/${sessionId}/vote/date`, { option_ids: [...selectedDateOptions] });
      }
      if (session.game_poll && selectedGameOptions.size > 0) {
        const expansionVotes = {};
        [...selectedGameOptions].forEach(optId => {
          const exps = selectedExpansionVotesByOption[optId];
          if (exps?.size > 0) expansionVotes[optId] = [...exps];
        });
        await api().post(`/gamesessions/${sessionId}/vote/game`, {
          option_ids: [...selectedGameOptions],
          ...(Object.keys(expansionVotes).length > 0 && { expansion_votes: expansionVotes }),
        });
      }
      toast.success('Votes recorded!');
      fetchSession();
    } catch (error) {
      toast.error('Failed to submit votes');
    } finally {
      setVoting(false);
    }
  };

  const toggleDateOption = (id) => {
    setSelectedDateOptions(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  };

  const toggleGameOption = (id) => {
    setSelectedGameOptions(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
        setSelectedExpansionVotesByOption(ex => { const u = { ...ex }; delete u[id]; return u; });
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const toggleExpansionVote = (optionId, expansionId) => {
    setSelectedGameOptions(prev => {
      if (prev.has(optionId)) return prev;
      return new Set([...prev, optionId]);
    });
    setSelectedExpansionVotesByOption(prev => {
      const set = new Set(prev[optionId] || []);
      if (set.has(expansionId)) set.delete(expansionId); else set.add(expansionId);
      return { ...prev, [optionId]: set };
    });
  };

  const handleCancel = async () => {
    try {
      await api().patch(`/gamesessions/${sessionId}/cancel`);
      toast.success('Session cancelled');
      fetchSession();
    } catch (error) {
      toast.error('Failed to cancel session');
    }
  };

  const handleWithdraw = async () => {
    try {
      await api().post(`/gamesessions/${sessionId}/respond`, { status: 'declined' });
      toast.success('You have withdrawn from the session');
      fetchSession();
    } catch (error) {
      toast.error('Failed to withdraw');
    }
  };

  // ---- Date poll admin edit mode ----

  const cancelDateEdit = () => {
    setDateEditMode(false);
    setPendingAddDates([]);
    setPendingRemoveDateIds(new Set());
  };

  const handleSaveDateChanges = async () => {
    const hasPending = pendingAddDates.length > 0 || pendingRemoveDateIds.size > 0;
    if (!hasPending) { cancelDateEdit(); return; }
    try {
      await Promise.all([
        ...pendingAddDates.map(date =>
          api().post(`/gamesessions/${sessionId}/poll/date/options`, { date: date.toISOString() })
        ),
        ...[...pendingRemoveDateIds].map(id =>
          api().delete(`/gamesessions/${sessionId}/poll/date/options/${id}`)
        ),
      ]);
      toast.success('Date poll updated');
      cancelDateEdit();
      fetchSession();
    } catch (error) {
      toast.error('Failed to update date poll');
    }
  };

  const handleCalendarDayClick = (day, modifiers) => {
    if (modifiers.disabled) return;

    if (dateEditMode && isAdmin) {
      const option = session.date_poll?.options.find(o => isSameDay(new Date(o.date), day));
      if (option) {
        // Toggle removal of existing poll date (only 0-vote dates reach here — voted ones are disabled)
        setPendingRemoveDateIds(prev => {
          const next = new Set(prev);
          if (next.has(option.id)) next.delete(option.id); else next.add(option.id);
          return next;
        });
      } else {
        // Toggle pending addition of a new date
        const alreadyPending = pendingAddDates.some(d => isSameDay(d, day));
        setPendingAddDates(prev =>
          alreadyPending ? prev.filter(d => !isSameDay(d, day)) : [...prev, day]
        );
      }
      return;
    }

    // Normal vote mode
    const option = session.date_poll?.options.find(o => isSameDay(new Date(o.date), day));
    if (option && canVote) toggleDateOption(option.id);
  };

  const handleOpenGamePicker = async () => {
    setAddingGame(true);
    if (availableGames.length === 0) {
      setLoadingGames(true);
      try {
        const res = await api().get(`/gamesessions/available-games/${session.play_group_id}`);
        setAvailableGames(res.data.games || []);
      } catch {
        toast.error('Failed to load games');
      } finally {
        setLoadingGames(false);
      }
    }
  };

  const handleAddGameOption = async (game) => {
    try {
      await api().post(`/gamesessions/${sessionId}/poll/game/options`, {
        boardgame_id: game.id,
        expansion_ids: [],
      });
      toast.success('Game option added');
      setAddingGame(false);
      fetchSession();
    } catch (error) {
      toast.error(error?.response?.data?.detail || 'Failed to add game option');
    }
  };

  const handleRemoveGameOption = async (optionId) => {
    try {
      await api().delete(`/gamesessions/${sessionId}/poll/game/options/${optionId}`);
      toast.success('Game option removed');
      fetchSession();
    } catch (error) {
      toast.error(error?.response?.data?.detail || 'Failed to remove option');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  if (!session) return null;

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

  const statusColors = {
    proposed: 'status-proposed',
    voting: 'status-voting',
    closed: 'status-closed',
    cancelled: 'status-cancelled',
  };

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

  return (
    <div className="space-y-8 animate-fade-in" data-testid="gamesession-detail">
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-4 min-w-0">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => navigate('/sessions')}
            className="rounded-full shrink-0"
          >
            <ArrowLeft className="h-5 w-5" />
          </Button>
          <div className="min-w-0">
            <h1 className="text-3xl font-bold text-foreground truncate">{group?.name}</h1>
            <p className="text-muted-foreground mt-1">
              Created {format(new Date(session.created_at), 'MMMM d, yyyy')}
            </p>
          </div>
        </div>
        <div className="flex flex-col items-end gap-2 shrink-0">
          <Badge variant="outline" className={`${statusColors[session.status]} border`}>
            {session.status}
          </Badge>
          {isCreator && session.status !== 'closed' && session.status !== 'cancelled' && (
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="outline" className="rounded-full gap-2 text-destructive border-destructive hover:bg-destructive/10">
                  <Ban className="h-4 w-4" /> Cancel Session
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Cancel Session</AlertDialogTitle>
                  <AlertDialogDescription>
                    Are you sure you want to cancel this session? All participants will be notified.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Keep Session</AlertDialogCancel>
                  <AlertDialogAction onClick={handleCancel} className="bg-destructive hover:bg-destructive/90">
                    Cancel Session
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          )}
        </div>
      </div>

      {/* Response Banner (pending invite) */}
      {currentParticipant?.status === 'pending' && session.status !== 'cancelled' && (
        <Card className="bg-primary/10 border-primary/30">
          <CardContent className="flex flex-col sm:flex-row items-center justify-between py-4 gap-4">
            <p className="text-foreground font-medium">You've been invited to this session!</p>
            <div className="flex gap-3">
              <Button
                variant="outline"
                className="rounded-full gap-2"
                onClick={() => handleRespond('declined')}
                data-testid="decline-btn"
              >
                <X className="h-4 w-4" /> Decline
              </Button>
              <Button
                className="rounded-full bg-primary hover:bg-primary/90 gap-2"
                onClick={() => handleRespond('accepted')}
                data-testid="accept-btn"
              >
                <Check className="h-4 w-4" /> Accept
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Main Content */}
        <div className="lg:col-span-2 space-y-6 min-w-0">
          {/* Final Details (if closed) */}
          {session.status === 'closed' && (
            <Card className="bg-card border-border border-green-500/30">
              <CardHeader>
                <CardTitle className="text-xl flex items-center gap-2 text-green-400">
                  <CheckCircle2 className="h-5 w-5" /> Session Finalized
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {session.final_date && (
                  <div className="flex items-center gap-3">
                    <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center">
                      <CalendarIcon className="h-5 w-5 text-primary" />
                    </div>
                    <div>
                      <p className="text-sm text-muted-foreground">Date</p>
                      <p className="font-medium text-foreground">
                        {format(new Date(session.final_date), 'EEEE, MMMM d, yyyy')}
                      </p>
                    </div>
                  </div>
                )}
                {session.final_boardgame_id && games[session.final_boardgame_id] && (
                  <div className="flex items-center gap-3">
                    <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center">
                      <Dice6 className="h-5 w-5 text-primary" />
                    </div>
                    <div>
                      <p className="text-sm text-muted-foreground">Game</p>
                      <p className="font-medium text-foreground">
                        {games[session.final_boardgame_id].canonical_name}
                      </p>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {/* Date Section */}
          <Card className="bg-card border-border">
            <CardHeader>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <CardTitle className="text-xl flex items-center gap-2">
                    <CalendarIcon className="h-5 w-5" /> Date
                  </CardTitle>
                  <CardDescription className="mt-1">
                    {session.date_selection_type === 'fixed'
                      ? 'Fixed date'
                      : dateEditMode
                        ? 'Tap a date to add it · tap a highlighted date to remove it'
                        : 'Tap a highlighted date to vote'}
                  </CardDescription>
                </div>
                {/* Admin: edit / save controls */}
                {isAdmin && session.status === 'voting' && session.date_selection_type !== 'fixed' && (
                  <div className="shrink-0">
                    {!dateEditMode ? (
                      <Button
                        variant="outline"
                        size="sm"
                        className="rounded-full gap-1.5"
                        onClick={() => setDateEditMode(true)}
                      >
                        <Pencil className="h-3.5 w-3.5" /> Edit
                      </Button>
                    ) : (
                      <div className="flex gap-2">
                        <Button variant="ghost" size="sm" className="rounded-full" onClick={cancelDateEdit}>
                          Cancel
                        </Button>
                        <Button
                          size="sm"
                          className="rounded-full"
                          disabled={pendingChangeCount === 0}
                          onClick={handleSaveDateChanges}
                        >
                          Save{pendingChangeCount > 0 ? ` (${pendingChangeCount})` : ''}
                        </Button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </CardHeader>
            <CardContent>
              {session.date_selection_type === 'fixed' ? (
                <div className="p-4 rounded-lg bg-secondary/50">
                  <p className="font-medium text-foreground">
                    {session.fixed_date ? format(new Date(session.fixed_date), 'EEEE, MMMM d, yyyy') : 'No date set'}
                  </p>
                </div>
              ) : session.date_poll ? (
                <div className="space-y-3">
                  {/* Full-width inline calendar */}
                  <Calendar
                    defaultMonth={calendarDefaultMonth}
                    modifiers={calendarModifiers}
                    modifiersClassNames={calendarModifierClassNames}
                    disabled={calendarDisabled}
                    onDayClick={handleCalendarDayClick}
                    classNames={{
                      months: "flex flex-col w-full",
                      month: "w-full space-y-3",
                      caption: "flex justify-center pt-1 relative items-center",
                      caption_label: "text-sm font-medium",
                      table: "w-full border-collapse",
                      head_row: "flex w-full",
                      head_cell: "flex-1 text-muted-foreground font-normal text-[0.8rem] text-center rounded-md",
                      row: "flex w-full mt-1",
                      cell: "flex-1 relative p-0 text-center text-sm focus-within:relative focus-within:z-20",
                      day: "w-full h-9 p-0 font-normal rounded-md transition-colors hover:bg-accent hover:text-accent-foreground aria-selected:opacity-100 focus-visible:outline-none",
                      day_today: "bg-accent text-accent-foreground",
                      day_disabled: "text-muted-foreground opacity-30 cursor-not-allowed hover:bg-transparent hover:text-muted-foreground",
                      day_outside: "text-muted-foreground opacity-40",
                    }}
                  />

                  {/* Edit mode legend */}
                  {dateEditMode && (
                    <div className="flex flex-wrap gap-3 text-xs text-muted-foreground px-1">
                      <span className="flex items-center gap-1.5">
                        <span className="inline-block h-3 w-3 rounded-sm ring-2 ring-inset ring-primary/60" />
                        in poll
                      </span>
                      <span className="flex items-center gap-1.5">
                        <span className="inline-block h-3 w-3 rounded-sm bg-emerald-500/20 ring-2 ring-inset ring-emerald-500/60" />
                        will be added
                      </span>
                      <span className="flex items-center gap-1.5">
                        <span className="inline-block h-3 w-3 rounded-sm bg-destructive/20 ring-2 ring-inset ring-destructive/50" />
                        will be removed
                      </span>
                    </div>
                  )}

                  {/* Collapsible date list */}
                  <div>
                    <button
                      className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition-colors py-1"
                      onClick={() => setShowDateList(prev => !prev)}
                    >
                      <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", showDateList && "rotate-180")} />
                      {showDateList
                        ? 'Hide dates'
                        : `${pollOptions.length} date option${pollOptions.length !== 1 ? 's' : ''} · tap to see votes`}
                    </button>
                    {showDateList && (
                      <div className="space-y-1 mt-1">
                        {pollOptions
                          .slice()
                          .sort((a, b) => new Date(a.date) - new Date(b.date))
                          .map(option => {
                            const voteCount = (session.date_poll.votes ?? []).filter(v => v.option_id === option.id).length;
                            const isSelected = selectedDateOptions.has(option.id);
                            const isPendingRemove = pendingRemoveDateIds.has(option.id);
                            return (
                              <div
                                key={option.id}
                                className={cn(
                                  'flex items-center justify-between px-3 py-1.5 rounded-lg text-sm transition-colors',
                                  isPendingRemove
                                    ? 'bg-destructive/10 border border-destructive/20 text-destructive line-through'
                                    : isSelected
                                      ? 'bg-primary/10 border border-primary/30 text-primary'
                                      : 'bg-secondary/50 text-foreground'
                                )}
                              >
                                <span className="font-medium">
                                  {format(new Date(option.date), 'EEE, MMM d')}
                                  {option.time && (
                                    <span className="ml-1 text-muted-foreground font-normal">· {option.time}</span>
                                  )}
                                </span>
                                <span className={cn(
                                  'text-xs',
                                  isPendingRemove ? 'text-destructive' : isSelected ? 'text-primary' : 'text-muted-foreground'
                                )}>
                                  {voteCount} vote{voteCount !== 1 ? 's' : ''}
                                </span>
                              </div>
                            );
                          })}
                        {pendingAddDates.map((date, i) => (
                          <div
                            key={`pending-${i}`}
                            className="flex items-center justify-between px-3 py-1.5 rounded-lg text-sm bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400"
                          >
                            <span className="font-medium">{format(date, 'EEE, MMM d')} <span className="font-normal text-xs">(pending)</span></span>
                            <span className="text-xs">new</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <p className="text-muted-foreground">No date poll configured</p>
              )}
            </CardContent>
          </Card>

          {/* Game Section */}
          <Card className="bg-card border-border">
            <CardHeader>
              <CardTitle className="text-xl flex items-center gap-2">
                <Dice6 className="h-5 w-5" /> Game
              </CardTitle>
              <CardDescription>
                {session.game_selection_type === 'fixed' ? 'Selected game' : 'Vote for your preferred game'}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {session.game_selection_type === 'fixed' ? (
                <>
                  {session.status === 'voting' && session.fixed_boardgame_id && games[session.fixed_boardgame_id] ? (
                    <GameRichItem game={games[session.fixed_boardgame_id]} acceptedCount={acceptedCount} />
                  ) : (
                    <div className="p-4 rounded-lg bg-secondary/50">
                      <p className="font-medium text-foreground">
                        {session.fixed_boardgame_id && games[session.fixed_boardgame_id]
                          ? games[session.fixed_boardgame_id].canonical_name
                          : 'No game selected'}
                      </p>
                    </div>
                  )}
                  {session.fixed_expansion_ids?.length > 0 && (
                    <div className="mt-2 space-y-1">
                      {session.fixed_expansion_ids.map(eid => {
                        const exp = games[eid];
                        if (!exp) return null;
                        return (
                          <div key={eid} className="ml-6 flex items-center gap-3 p-2 rounded-lg border border-primary/30 bg-primary/5">
                            <Checkbox checked disabled className="self-center shrink-0" />
                            {exp.image_url
                              ? <img src={exp.image_url} alt="" className="h-8 w-8 rounded object-cover shrink-0" />
                              : <div className="h-8 w-8 rounded bg-secondary flex items-center justify-center shrink-0"><Dice6 className="h-4 w-4 text-muted-foreground" /></div>
                            }
                            <p className="flex-1 min-w-0 text-sm font-medium text-foreground truncate">{exp.canonical_name}</p>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </>
              ) : session.game_poll ? (
                <div className="space-y-4">
                  <div className="space-y-2">
                    {session.game_poll.options.map((option) => {
                      const game = games[option.boardgame_id];
                      const voteCount = session.game_poll.votes.filter(v => v.option_id === option.id).length;
                      const checked = selectedGameOptions.has(option.id);

                      const expansionSubList = (option.expansion_ids || []).length > 0 ? (
                        <div className="mt-1 space-y-1">
                          {(option.expansion_ids || []).map(eid => {
                            const exp = games[eid];
                            if (!exp) return null;
                            const expChecked = (selectedExpansionVotesByOption[option.id] || new Set()).has(eid);
                            return (
                              <div
                                key={eid}
                                onClick={() => canVote && toggleExpansionVote(option.id, eid)}
                                className={cn(
                                  "ml-6 flex items-center gap-3 p-2 rounded-lg border transition-colors",
                                  canVote ? "cursor-pointer" : "cursor-default",
                                  expChecked ? "border-primary/50 bg-primary/5" : "border-border hover:bg-secondary/50"
                                )}
                              >
                                {exp.image_url
                                  ? <img src={exp.image_url} alt="" className="h-8 w-8 rounded object-cover shrink-0" />
                                  : <div className="h-8 w-8 rounded bg-secondary flex items-center justify-center shrink-0"><Dice6 className="h-4 w-4 text-muted-foreground" /></div>
                                }
                                <p className="flex-1 min-w-0 text-sm font-medium text-foreground truncate">{exp.canonical_name}</p>
                              </div>
                            );
                          })}
                        </div>
                      ) : null;

                      const removeBtn = isAdmin && session.status === 'voting' && voteCount === 0 && (
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-7 w-7 text-destructive hover:bg-destructive/10 shrink-0"
                          onClick={(e) => { e.stopPropagation(); handleRemoveGameOption(option.id); }}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      );

                      if (session.status === 'voting' && game) {
                        return (
                          <div key={option.id}>
                            <div
                              onClick={() => canVote && toggleGameOption(option.id)}
                              className={cn(
                                "flex items-stretch gap-3 p-3 rounded-lg border transition-colors",
                                canVote
                                  ? checked
                                    ? "border-primary bg-primary/10 cursor-pointer"
                                    : "border-border hover:bg-secondary/50 cursor-pointer"
                                  : "border-border cursor-default"
                              )}
                            >
                              <GameRichItem game={game} acceptedCount={acceptedCount} voteCount={voteCount} />
                              {removeBtn}
                            </div>
                            {expansionSubList}
                          </div>
                        );
                      }

                      return (
                        <div key={option.id}>
                          <div className="flex items-center justify-between p-3 rounded-lg bg-secondary/50">
                            <div className="flex items-center gap-3 min-w-0 overflow-hidden">
                              <Checkbox
                                id={`game-${option.id}`}
                                checked={checked}
                                onCheckedChange={() => canVote && toggleGameOption(option.id)}
                                disabled={!canVote}
                              />
                              <Label htmlFor={`game-${option.id}`} className="cursor-pointer">
                                {game?.canonical_name || 'Unknown Game'}
                                {game?.playing_time && (
                                  <span className="text-muted-foreground ml-2">({game.playing_time} min)</span>
                                )}
                              </Label>
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              <Badge variant="secondary">{voteCount} vote{voteCount !== 1 ? 's' : ''}</Badge>
                              {removeBtn}
                            </div>
                          </div>
                          {expansionSubList}
                        </div>
                      );
                    })}
                  </div>

                  {isAdmin && session.status === 'voting' && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="rounded-full gap-2"
                      onClick={handleOpenGamePicker}
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Game
                    </Button>
                  )}
                </div>
              ) : (
                <p className="text-muted-foreground">No game poll configured</p>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Sidebar - Participants */}
        <div className="min-w-0">
          <Card className="bg-card border-border">
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <Users className="h-5 w-5" /> Participants ({participants.length})
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {participants.map((participant) => (
                  <div
                    key={participant.user_id}
                    className="flex items-center justify-between p-3 rounded-lg bg-secondary/50"
                  >
                    <div className="flex items-center gap-3 min-w-0 overflow-hidden">
                      <div className="h-8 w-8 rounded-full bg-primary/20 flex items-center justify-center">
                        <span className="text-xs font-medium text-primary">
                          {(participant.display_name || participant.nickname || '?')[0].toUpperCase()}
                        </span>
                      </div>
                      <div>
                        <p className="text-sm font-medium text-foreground truncate">
                          {participant.display_name || participant.nickname}
                        </p>
                        {participant.user_id === session.created_by && (
                          <p className="text-xs text-muted-foreground">Creator</p>
                        )}
                      </div>
                    </div>
                    <StatusIcon status={participant.status} />
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Bottom action bar */}
      {(canVote || canWithdraw) && (
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-4 border-t border-border">
          {canWithdraw && (
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="outline" className="rounded-full gap-2 text-destructive border-destructive hover:bg-destructive/10">
                  <LogOut className="h-4 w-4" /> Withdraw
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Withdraw from Session</AlertDialogTitle>
                  <AlertDialogDescription>
                    Are you sure you want to withdraw? Your votes will no longer count.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Stay</AlertDialogCancel>
                  <AlertDialogAction onClick={handleWithdraw} className="bg-destructive hover:bg-destructive/90">
                    Withdraw
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          )}
          {canVote && (
            <Button
              onClick={handleSubmitVotes}
              disabled={!canSubmit || voting}
              className="rounded-full px-8 sm:ml-auto"
              data-testid="submit-votes-btn"
            >
              {voting ? 'Submitting...' : 'Submit Votes'}
            </Button>
          )}
        </div>
      )}

      {/* Admin: game picker sheet */}
      <Sheet open={addingGame} onOpenChange={setAddingGame}>
        <SheetContent side="right" className="w-full sm:max-w-md overflow-y-auto">
          <SheetHeader>
            <SheetTitle>Add Game to Poll</SheetTitle>
          </SheetHeader>
          <div className="mt-4 space-y-2">
            {loadingGames ? (
              <div className="flex items-center justify-center py-8">
                <div className="animate-spin rounded-full h-6 w-6 border-2 border-primary border-t-transparent" />
              </div>
            ) : availableGames.length === 0 ? (
              <p className="text-muted-foreground text-sm">No games available.</p>
            ) : (
              availableGames.map(game => (
                <div
                  key={game.id}
                  onClick={() => handleAddGameOption(game)}
                  className="flex items-center gap-3 p-3 rounded-lg border border-border hover:bg-secondary/50 cursor-pointer transition-colors"
                >
                  {game.image_url
                    ? <img src={game.image_url} alt="" className="h-10 w-10 rounded object-cover shrink-0" />
                    : <div className="h-10 w-10 rounded bg-secondary flex items-center justify-center shrink-0"><Dice6 className="h-5 w-5 text-muted-foreground" /></div>
                  }
                  <div className="min-w-0">
                    <p className="font-medium text-foreground truncate">{game.canonical_name}</p>
                    {game.playing_time && (
                      <p className="text-xs text-muted-foreground">{game.playing_time} min</p>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </SheetContent>
      </Sheet>
    </div>
  );
};

const StatusIcon = ({ status }) => {
  switch (status) {
    case 'accepted':
      return <CheckCircle2 className="h-5 w-5 text-green-500" />;
    case 'declined':
      return <XCircle className="h-5 w-5 text-red-500" />;
    default:
      return <Clock className="h-5 w-5 text-yellow-500" />;
  }
};

export default GameSessionDetailPage;
