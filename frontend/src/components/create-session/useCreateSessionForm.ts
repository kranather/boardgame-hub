// State and logic of the session creation wizard (F5-03): the page and the
// step components only render it.
import { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useAuth } from '../../contexts/AuthContext';
import { toast } from 'sonner';
import { format, startOfDay } from 'date-fns';
import { gamesFromAvailableResponse } from '../../lib/availableGames';
import { toMember } from '../../lib/members';
import { errorMessage } from '../../lib/api';
import { queryKeys } from '../../lib/queryClient';
import type { AvailableGame, AvailableGamesResponse, PlayGroup } from '../../lib/types';

const NO_GROUPS: PlayGroup[] = [];

export const STEP_LABELS = ['Group', 'Participants', 'Date', 'Games', 'Review'];

interface CreateSessionFormOptions {
  preselectedGroup?: string | null;
  onCreated: (sessionId: string) => void;
}

export const useCreateSessionForm = ({ preselectedGroup, onCreated }: CreateSessionFormOptions) => {
  const { api, user } = useAuth();

  const [step, _setStep] = useState(1);
  const [maxReachedStep, setMaxReachedStep] = useState(1);

  const setStep = useCallback((s: number) => {
    _setStep(s);
    setMaxReachedStep((prev) => Math.max(prev, s));
  }, []);
  const [creating, setCreating] = useState(false);

  // Form state
  const [selectedGroup, setSelectedGroup] = useState(preselectedGroup || '');
  const [dateSelectionType, setDateSelectionType] = useState<string>('fixed');
  const [fixedDate, setFixedDate] = useState<Date | null>(null);
  const [showFixedTime, setShowFixedTime] = useState(false);
  const [fixedTime, setFixedTime] = useState('');
  const [selectedDates, setSelectedDates] = useState<Date[]>([]);
  const [dateTimes, setDateTimes] = useState<Record<string, string | undefined>>({});
  const [globalPollTime, setGlobalPollTime] = useState('');
  const [showGlobalPollTime, setShowGlobalPollTime] = useState(false);
  const [showPerDayTimes, setShowPerDayTimes] = useState(false);
  const [gameSelectionType, setGameSelectionType] = useState<string>('fixed');
  const [fixedGameId, setFixedGameId] = useState('');
  const [selectedGameIds, setSelectedGameIds] = useState<string[]>([]);
  const [gameSource, setGameSource] = useState('group');
  const [gameSearch, setGameSearch] = useState('');
  const [playerFilters, setPlayerFilters] = useState<number[]>([]);
  const [sortBy, setSortBy] = useState<'weight' | 'rating' | null>(null);
  const [deadline, setDeadline] = useState<Date | null>(null);
  const [openExpansions, setOpenExpansions] = useState(new Set<string>());
  const [selectedExpansionsByGame, setSelectedExpansionsByGame] = useState<Record<string, Set<string>>>({});
  const [showGameSourcePicker, setShowGameSourcePicker] = useState(false);
  const [selectedParticipants, setSelectedParticipants] = useState<string[]>([]);

  // The groups of the user, asked again every time the wizard opens
  const { data: loadedGroups, isLoading: loadingGroups, error: groupsError } = useQuery<PlayGroup[]>({
    queryKey: queryKeys.groups,
    queryFn: async () => (await api().get('/playgroups')).data,
    staleTime: 0,
  });
  const groups = loadedGroups ?? NO_GROUPS;
  useEffect(() => {
    if (groupsError) toast.error('Failed to load groups');
  }, [groupsError]);

  // Pre-select the group and skip to step 2 when the choice is obvious. Done
  // once, when the groups first arrive: a later reload must not undo the user.
  const [groupChosen, setGroupChosen] = useState(false);
  const preselectionDone = useRef(false);
  const preferredGroupId = user?.preferred_group_id;
  useEffect(() => {
    if (!loadedGroups || preselectionDone.current) return;
    preselectionDone.current = true;
    if (preselectedGroup) {
      setSelectedGroup(preselectedGroup);
      setStep(2);
    } else if (loadedGroups.length === 1) {
      setSelectedGroup(loadedGroups[0].id);
      setStep(2);
    } else if (preferredGroupId) {
      const preferred = loadedGroups.find((g) => g.id === preferredGroupId);
      if (preferred) {
        setSelectedGroup(preferred.id);
        setStep(2);
      }
    }
    setGroupChosen(true);
  }, [loadedGroups, preselectedGroup, preferredGroupId, setStep]);
  const loading = loadingGroups || (!!loadedGroups && !groupChosen);

  // The games the group can play, for the source chosen (its own library or
  // everyone's). Asked again every time: the owners may have hidden some.
  const { data: availableResponse, error: gamesError } = useQuery<AvailableGamesResponse>({
    queryKey: queryKeys.availableGames(selectedGroup, gameSource),
    queryFn: async () =>
      (await api().get(`/gamesessions/available-games/${selectedGroup}?source=${gameSource}`)).data,
    enabled: !!selectedGroup,
    staleTime: 0,
  });
  const availableGames = useMemo(() => gamesFromAvailableResponse(availableResponse), [availableResponse]);
  const groupSize = availableResponse?.group_size ?? 0;
  useEffect(() => {
    if (gamesError) console.error('Failed to load games:', gamesError);
  }, [gamesError]);
  // another list of games: the search, filters and sorting start over
  useEffect(() => {
    setGameSearch('');
    setPlayerFilters([]);
    setSortBy(null);
  }, [selectedGroup, gameSource]);

  // The members of the group already carry nickname, avatar and colour (F5-06)
  const currentGroup = groups.find((g) => g.id === selectedGroup);
  const groupMemberDetails = useMemo(
    () => (currentGroup ? currentGroup.members.map((m) => toMember(m)) : []),
    [currentGroup]
  );
  // everyone is invited until the user leaves someone out
  useEffect(() => {
    if (currentGroup) setSelectedParticipants(currentGroup.members.map(m => m.user_id));
  }, [currentGroup]);

  const handleGameToggle = (game: AvailableGame) => {
    const gameId = game.id;
    if (selectedGameIds.includes(gameId)) {
      setSelectedGameIds(selectedGameIds.filter(id => id !== gameId));
      setSelectedExpansionsByGame(prev => { const n = { ...prev }; delete n[gameId]; return n; });
    } else {
      setSelectedGameIds([...selectedGameIds, gameId]);
    }
  };

  const handleFixedGameSelect = (game: AvailableGame) => {
    if (game.incompatible) return;
    setFixedGameId(game.id);
  };

  const handleSubmit = async () => {
    setCreating(true);
    try {
      const payload: Record<string, unknown> = {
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
      const sorted = [...selectedDates].sort((a, b) => b.getTime() - a.getTime());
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
      const latest = [...selectedDates].sort((a, b) => b.getTime() - a.getTime())[0];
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
  }, [deadline, latestSessionDateKey]);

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

// What the steps of the wizard receive
export type CreateSessionForm = ReturnType<typeof useCreateSessionForm>;
