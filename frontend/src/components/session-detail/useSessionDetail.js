// State, loading and actions of the session detail page (F5-04): the page and
// its sections only render what this returns.
import { useState, useEffect } from 'react';
import { useAuth } from '../../contexts/AuthContext';
import { toast } from 'sonner';
import { isSameDay } from 'date-fns';
import { toMember } from '../../lib/members';
import { gamesFromAvailableResponse } from '../../lib/availableGames';
import { errorMessage } from '../../lib/api';
import { computeTopOptionIds, deriveSessionView } from './sessionView';

export const useSessionDetail = ({ sessionId, navigate }) => {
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
  const [notFound, setNotFound] = useState(false);

  // Date poll admin edit mode
  const [dateEditMode, setDateEditMode] = useState(false);
  const [pendingAddDates, setPendingAddDates] = useState([]);
  const [pendingRemoveDateIds, setPendingRemoveDateIds] = useState(new Set());
  const [showDateList, setShowDateList] = useState(false);

  // Admin: add game option
  const [addingGame, setAddingGame] = useState(false);
  const [availableGames, setAvailableGames] = useState([]);
  const [loadingGames, setLoadingGames] = useState(false);

  // Admin: force-close modal
  const [forceCloseOpen, setForceCloseOpen] = useState(false);
  const [forceCloseDateId, setForceCloseDateId] = useState(null);
  const [forceCloseGameId, setForceCloseGameId] = useState(null);
  const [forceClosing, setForceClosing] = useState(false);

  const view = session ? deriveSessionView({ dateEditMode, group, participants, pendingAddDates, pendingRemoveDateIds, selectedDateOptions, selectedGameOptions, session, user, voting }) : {};
  const { isAdmin, canVote } = view;

  const fetchSession = async () => {
    try {
      const sessionRes = await api().get(`/gamesessions/${sessionId}`);
      setSession(sessionRes.data);

      const groupRes = await api().get(`/playgroups/${sessionRes.data.play_group_id}`);
      setGroup(groupRes.data);

      // The participants come with nickname, avatar and colour (F4-08, F5-06)
      const participantDetails = sessionRes.data.participants.map(toMember);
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
      if (error?.response?.status === 404) {
        setNotFound(true);
      } else {
        toast.error('Failed to load session');
        navigate('/sessions');
      }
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
        setAvailableGames(gamesFromAvailableResponse(res.data));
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
      toast.error(errorMessage(error, 'Failed to add game option'));
    }
  };

  const handleRemoveGameOption = async (optionId) => {
    try {
      await api().delete(`/gamesessions/${sessionId}/poll/game/options/${optionId}`);
      toast.success('Game option removed');
      fetchSession();
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to remove option'));
    }
  };

  const openForceClose = () => {
    // Pre-select a sensible default when a single top candidate exists; when
    // tied or empty, leave unselected so the admin must choose explicitly.
    const dateTied = computeTopOptionIds(session?.date_poll);
    const gameTied = computeTopOptionIds(session?.game_poll);
    setForceCloseDateId(session?.date_poll && dateTied.size === 1 ? [...dateTied][0] : null);
    setForceCloseGameId(session?.game_poll && gameTied.size === 1 ? [...gameTied][0] : null);
    setForceCloseOpen(true);
  };

  const handleForceClose = async () => {
    setForceClosing(true);
    try {
      await api().post(`/gamesessions/${sessionId}/force-close`, {
        date_option_id: session.date_poll ? forceCloseDateId : null,
        boardgame_option_id: session.game_poll ? forceCloseGameId : null,
      });
      toast.success('Session finalized');
      setForceCloseOpen(false);
      fetchSession();
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to finalize session'));
    } finally {
      setForceClosing(false);
    }
  };

  return {
    user,
    ...view,
    addingGame,
    availableGames,
    cancelDateEdit,
    dateEditMode,
    forceCloseDateId,
    forceCloseGameId,
    forceCloseOpen,
    forceClosing,
    games,
    group,
    handleAddGameOption,
    handleCalendarDayClick,
    handleCancel,
    handleForceClose,
    handleOpenGamePicker,
    handleRemoveGameOption,
    handleRespond,
    handleSaveDateChanges,
    handleSubmitVotes,
    handleWithdraw,
    loading,
    loadingGames,
    notFound,
    openForceClose,
    participants,
    pendingAddDates,
    pendingRemoveDateIds,
    selectedDateOptions,
    selectedExpansionVotesByOption,
    selectedGameOptions,
    session,
    setAddingGame,
    setDateEditMode,
    setForceCloseDateId,
    setForceCloseGameId,
    setForceCloseOpen,
    setShowDateList,
    showDateList,
    toggleExpansionVote,
    toggleGameOption,
    voting,
  };
};
