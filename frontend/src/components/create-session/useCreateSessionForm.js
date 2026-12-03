// State and logic of the session creation wizard (F5-03): the page and the
// step components only render it.
import { useState, useEffect } from 'react';
import { useAuth } from '../../contexts/AuthContext';
import { toast } from 'sonner';
import { format, startOfDay } from 'date-fns';
import { gamesFromAvailableResponse } from '../../lib/availableGames';
import { toMember } from '../../lib/members';
import { errorMessage } from '../../lib/api';

export const STEP_LABELS = ['Group', 'Participants', 'Date', 'Games', 'Review'];

export const useCreateSessionForm = ({ preselectedGroup, onCreated }) => {
  const { api, user } = useAuth();

  const [step, _setStep] = useState(1);
  const [maxReachedStep, setMaxReachedStep] = useState(1);

  const setStep = (s) => {
    _setStep(s);
    setMaxReachedStep((prev) => Math.max(prev, s));
  };
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [groups, setGroups] = useState([]);
  const [availableGames, setAvailableGames] = useState([]);
  const [groupSize, setGroupSize] = useState(0);

  // Form state
  const [selectedGroup, setSelectedGroup] = useState(preselectedGroup || '');
  const [dateSelectionType, setDateSelectionType] = useState('fixed');
  const [fixedDate, setFixedDate] = useState(null);
  const [showFixedTime, setShowFixedTime] = useState(false);
  const [fixedTime, setFixedTime] = useState('');
  const [selectedDates, setSelectedDates] = useState([]);
  const [dateTimes, setDateTimes] = useState({});
  const [globalPollTime, setGlobalPollTime] = useState('');
  const [showGlobalPollTime, setShowGlobalPollTime] = useState(false);
  const [showPerDayTimes, setShowPerDayTimes] = useState(false);
  const [gameSelectionType, setGameSelectionType] = useState('fixed');
  const [fixedGameId, setFixedGameId] = useState('');
  const [selectedGameIds, setSelectedGameIds] = useState([]);
  const [gameSource, setGameSource] = useState('group');
  const [gameSearch, setGameSearch] = useState('');
  const [playerFilters, setPlayerFilters] = useState([]);
  const [sortBy, setSortBy] = useState(null); // null | 'weight' | 'rating'
  const [deadline, setDeadline] = useState(null);
  const [openExpansions, setOpenExpansions] = useState(new Set());
  const [selectedExpansionsByGame, setSelectedExpansionsByGame] = useState({});
  const [showGameSourcePicker, setShowGameSourcePicker] = useState(false);
  const [groupMemberDetails, setGroupMemberDetails] = useState([]);
  const [selectedParticipants, setSelectedParticipants] = useState([]);

  useEffect(() => {
    const fetchGroups = async () => {
      try {
        const response = await api().get('/playgroups');
        const fetchedGroups = response.data;
        setGroups(fetchedGroups);
        // Pre-select the group and skip to step 2 when the choice is obvious
        if (preselectedGroup) {
          setSelectedGroup(preselectedGroup);
          setStep(2);
        } else if (fetchedGroups.length === 1) {
          setSelectedGroup(fetchedGroups[0].id);
          setStep(2);
        } else if (user?.preferred_group_id) {
          const preferred = fetchedGroups.find(g => g.id === user.preferred_group_id);
          if (preferred) {
            setSelectedGroup(preferred.id);
            setStep(2);
          }
        }
      } catch (error) {
        toast.error('Failed to load groups');
      } finally {
        setLoading(false);
      }
    };
    fetchGroups();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api]);

  useEffect(() => {
    if (selectedGroup) {
      fetchAvailableGames();
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedGroup, gameSource]);

  useEffect(() => {
    if (!selectedGroup || groups.length === 0) return;
    const currentGroup = groups.find(g => g.id === selectedGroup);
    if (!currentGroup) return;
    // The members of the group already carry nickname, avatar and colour (F5-06)
    const details = currentGroup.members.map(toMember);
    setGroupMemberDetails(details);
    setSelectedParticipants(details.map(d => d.user_id));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedGroup, groups]);

  const fetchAvailableGames = async () => {
    try {
      const response = await api().get(`/gamesessions/available-games/${selectedGroup}?source=${gameSource}`);
      setAvailableGames(gamesFromAvailableResponse(response.data));
      setGroupSize(response.data?.group_size ?? 0);
      setGameSearch('');
      setPlayerFilters([]);
      setSortBy(null);
    } catch (error) {
      console.error('Failed to load games:', error);
    }
  };

  const handleGameToggle = (game) => {
    const gameId = game.id;
    if (selectedGameIds.includes(gameId)) {
      setSelectedGameIds(selectedGameIds.filter(id => id !== gameId));
      setSelectedExpansionsByGame(prev => { const n = { ...prev }; delete n[gameId]; return n; });
    } else {
      setSelectedGameIds([...selectedGameIds, gameId]);
    }
  };

  const handleFixedGameSelect = (game) => {
    if (game.incompatible) return;
    setFixedGameId(game.id);
  };

  const handleSubmit = async () => {
    setCreating(true);
    try {
      const payload = {
        play_group_id: selectedGroup,
        date_selection_type: dateSelectionType,
        game_selection_type: gameSelectionType,
        game_source: gameSource,
      };

      if (dateSelectionType === 'fixed' && fixedDate) {
        const dt = new Date(fixedDate);
        if (fixedTime) {
          const [h, m] = fixedTime.split(':').map(Number);
          dt.setHours(h, m, 0, 0);
        }
        payload.fixed_date = dt.toISOString();
      } else if (dateSelectionType === 'poll' && selectedDates.length > 0) {
        payload.date_options = selectedDates.map(date => ({
          date: date.toISOString(),
          time: dateTimes[format(date, 'yyyy-MM-dd')] || globalPollTime || null,
        }));
      }

      if (gameSelectionType === 'fixed' && fixedGameId) {
        payload.fixed_boardgame_id = fixedGameId;
        payload.fixed_expansion_ids = Array.from(selectedExpansionsByGame[fixedGameId] || []);
      } else if (gameSelectionType === 'poll' && selectedGameIds.length > 0) {
        payload.game_options = selectedGameIds.map(id => ({
          boardgame_id: id,
          expansion_ids: Array.from(selectedExpansionsByGame[id] || []),
        }));
      }

      if (deadline) {
        payload.deadline = deadline.toISOString();
      }

      payload.invited_user_ids = selectedParticipants;

      const response = await api().post('/gamesessions', payload);
      toast.success('Session created!');
      onCreated(response.data.id);
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to create session'));
    } finally {
      setCreating(false);
    }
  };

  // Latest session date (normalized to yyyy-MM-dd) — deadline must be strictly before this
  const latestSessionDateKey = (() => {
    if (dateSelectionType === 'fixed' && fixedDate) return format(fixedDate, 'yyyy-MM-dd');
    if (dateSelectionType === 'poll' && selectedDates.length > 0) {
      const sorted = [...selectedDates].sort((a, b) => b - a);
      return format(sorted[0], 'yyyy-MM-dd');
    }
    return null;
  })();

  // First day the deadline calendar allows to be picked — used as defaultMonth
  // so the calendar opens on that month instead of "today" when the earliest
  // selectable day is further in the future. The deadline must be on or after
  // the latest session date, so that drives where the calendar lands.
  const deadlineCalendarDefaultMonth = (() => {
    const today = startOfDay(new Date());
    if (dateSelectionType === 'fixed' && fixedDate && fixedDate > today) return fixedDate;
    if (dateSelectionType === 'poll' && selectedDates.length > 0) {
      const latest = [...selectedDates].sort((a, b) => b - a)[0];
      if (latest > today) return latest;
    }
    return today;
  })();

  // Reset deadline if the user goes back and moves dates forward, making the deadline too early
  useEffect(() => {
    if (deadline && latestSessionDateKey) {
      const deadlineKey = format(deadline, 'yyyy-MM-dd');
      if (deadlineKey < latestSessionDateKey) {
        setDeadline(null);
      }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latestSessionDateKey]);

  const canProceedStep1 = selectedGroup;
  const canProceedStep2 = selectedParticipants.length > 0;
  const canProceedStep3 = dateSelectionType === 'fixed'
    ? fixedDate
    : selectedDates.length > 0;
  const canProceedStep4 = gameSelectionType === 'fixed'
    ? fixedGameId
    : selectedGameIds.length > 0;


  return {
    availableGames,
    canProceedStep1,
    canProceedStep2,
    canProceedStep3,
    canProceedStep4,
    creating,
    dateSelectionType,
    dateTimes,
    deadline,
    deadlineCalendarDefaultMonth,
    fixedDate,
    fixedGameId,
    fixedTime,
    gameSearch,
    gameSelectionType,
    gameSource,
    globalPollTime,
    groupMemberDetails,
    groupSize,
    groups,
    handleFixedGameSelect,
    handleGameToggle,
    handleSubmit,
    latestSessionDateKey,
    loading,
    maxReachedStep,
    openExpansions,
    playerFilters,
    selectedDates,
    selectedExpansionsByGame,
    selectedGameIds,
    selectedGroup,
    selectedParticipants,
    setDateSelectionType,
    setDateTimes,
    setDeadline,
    setFixedDate,
    setFixedGameId,
    setFixedTime,
    setGameSearch,
    setGameSelectionType,
    setGameSource,
    setGlobalPollTime,
    setOpenExpansions,
    setPlayerFilters,
    setSelectedDates,
    setSelectedExpansionsByGame,
    setSelectedGameIds,
    setSelectedGroup,
    setSelectedParticipants,
    setShowFixedTime,
    setShowGameSourcePicker,
    setShowGlobalPollTime,
    setShowPerDayTimes,
    setSortBy,
    setStep,
    showFixedTime,
    showGameSourcePicker,
    showGlobalPollTime,
    showPerDayTimes,
    sortBy,
    step,
    user,
  };
};
