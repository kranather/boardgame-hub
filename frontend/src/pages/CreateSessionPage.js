import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { RadioGroup, RadioGroupItem } from '../components/ui/radio-group';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Checkbox } from '../components/ui/checkbox';
import { Calendar } from '../components/ui/calendar';
import { Badge } from '../components/ui/badge';
import { toast } from 'sonner';
import { ArrowLeft, ArrowRight, Calendar as CalendarIcon, Dice6, Users, Plus, Minus, X, Clock, Check, Search } from 'lucide-react';
import { format } from 'date-fns';
import { cn } from '../lib/utils';

const getRemainingCurrentWeek = () => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const dow = today.getDay(); // 0=Sun..6=Sat
  const daysUntilSunday = dow === 0 ? 0 : 7 - dow;
  return Array.from({ length: daysUntilSunday + 1 }, (_, i) => {
    const d = new Date(today);
    d.setDate(today.getDate() + i);
    return d;
  });
};

const getNextWeek = () => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const dow = today.getDay();
  const daysUntilNextMonday = dow === 0 ? 1 : 8 - dow;
  const monday = new Date(today);
  monday.setDate(today.getDate() + daysUntilNextMonday);
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(monday);
    d.setDate(monday.getDate() + i);
    return d;
  });
};

const weightColor = (w) => {
  if (w <= 2) return '#4ade80'; // green-400
  if (w <= 3) return '#facc15'; // yellow-400
  return '#f87171';             // red-400
};

const ratingColor = (r) => {
  const floor = Math.min(10, Math.max(1, Math.floor(r)));
  const map = {
    10: '#249563', 9: '#249563', 8: '#2fc482', 7: '#1d8acd',
    6: '#5369a2', 5: '#5369a2', 4: '#df4751', 3: '#df4751',
    2: '#db303b', 1: '#db303b',
  };
  return map[floor] ?? '#5369a2';
};

export const CreateSessionPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const preselectedGroup = searchParams.get('group');
  const { api, user } = useAuth();

  const [step, setStep] = useState(preselectedGroup ? 2 : 1);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [groups, setGroups] = useState([]);
  const [availableGames, setAvailableGames] = useState([]);
  const [groupSize, setGroupSize] = useState(0);

  // Form state
  const [selectedGroup, setSelectedGroup] = useState(preselectedGroup || '');
  const [dateSelectionType, setDateSelectionType] = useState('fixed');
  const [fixedDate, setFixedDate] = useState(null);
  const [selectedDates, setSelectedDates] = useState([]);
  const [dateTimes, setDateTimes] = useState({});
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

  useEffect(() => {
    const fetchGroups = async () => {
      try {
        const response = await api().get('/playgroups');
        const fetchedGroups = response.data;
        setGroups(fetchedGroups);
        if (!preselectedGroup) {
          if (fetchedGroups.length === 1) {
            setSelectedGroup(fetchedGroups[0].id);
            setStep(2);
          } else if (user?.preferred_group_id) {
            const preferred = fetchedGroups.find(g => g.id === user.preferred_group_id);
            if (preferred) {
              setSelectedGroup(preferred.id);
              setStep(2);
            }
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

  const fetchAvailableGames = async () => {
    try {
      const response = await api().get(`/gamesessions/available-games/${selectedGroup}?source=${gameSource}`);
      setAvailableGames(response.data.games);
      setGroupSize(response.data.group_size);
      setGameSearch('');
      setPlayerFilters([]);
      setSortBy(null);
    } catch (error) {
      console.error('Failed to load games:', error);
    }
  };

  const _getGameExpansions = (game) =>
    availableGames.filter(g => g.subtype === 'boardgameexpansion' && g.parent_bgg_id === game.bgg_id);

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
        payload.fixed_date = fixedDate.toISOString();
      } else if (dateSelectionType === 'poll' && selectedDates.length > 0) {
        payload.date_options = selectedDates.map(date => ({
          date: date.toISOString(),
          time: dateTimes[format(date, 'yyyy-MM-dd')] || null,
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

      const response = await api().post('/gamesessions', payload);
      toast.success('Session created!');
      navigate(`/sessions/${response.data.id}`);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to create session');
    } finally {
      setCreating(false);
    }
  };

  const skipGroupStep = !!preselectedGroup || (step >= 2 && !!selectedGroup && groups.length <= 1) || (step >= 2 && !!selectedGroup && selectedGroup === user?.preferred_group_id);
  const progressSteps = skipGroupStep ? [2, 3, 4] : [1, 2, 3, 4];
  const displayStep = skipGroupStep ? step - 1 : step;
  const totalSteps = skipGroupStep ? 3 : 4;

  const canProceedStep1 = selectedGroup;
  const canProceedStep2 = dateSelectionType === 'fixed'
    ? fixedDate
    : selectedDates.length > 0;
  const canProceedStep3 = gameSelectionType === 'fixed' 
    ? fixedGameId 
    : selectedGameIds.length > 0;

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-8 animate-fade-in" data-testid="create-session-page">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Button 
          variant="ghost" 
          size="icon"
          onClick={() => navigate('/sessions')}
          className="rounded-full"
        >
          <ArrowLeft className="h-5 w-5" />
        </Button>
        <div>
          <h1 className="text-3xl font-bold text-foreground">Create Game Session</h1>
          <p className="text-muted-foreground mt-1">
            Step {displayStep} of {totalSteps}
          </p>
        </div>
      </div>

      {/* Progress */}
      <div className="flex items-center gap-2">
        {progressSteps.map((s) => (
          <div
            key={s}
            className={cn(
              "flex-1 h-2 rounded-full transition-colors",
              s <= step ? "bg-primary" : "bg-secondary"
            )}
          />
        ))}
      </div>

      {/* Step 1: Select Group */}
      {step === 1 && (
        <Card className="bg-card border-border">
          <CardHeader>
            <CardTitle className="text-xl flex items-center gap-2">
              <Users className="h-5 w-5" /> Select Play Group
            </CardTitle>
            <CardDescription>
              Choose which group this session is for
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {groups.length === 0 ? (
              <div className="text-center py-8">
                <Users className="h-12 w-12 mx-auto text-muted-foreground mb-3" />
                <p className="text-muted-foreground mb-4">You need to be in a group first</p>
                <Button onClick={() => navigate('/groups')} className="rounded-full">
                  Create or Join Group
                </Button>
              </div>
            ) : (
              <RadioGroup value={selectedGroup} onValueChange={setSelectedGroup}>
                {groups.map((group) => (
                  <div 
                    key={group.id}
                    className={cn(
                      "flex items-center gap-3 p-4 rounded-lg border transition-colors cursor-pointer",
                      selectedGroup === group.id 
                        ? "border-primary bg-primary/10" 
                        : "border-border hover:bg-secondary/50"
                    )}
                    onClick={() => setSelectedGroup(group.id)}
                  >
                    <RadioGroupItem value={group.id} id={group.id} />
                    <Label htmlFor={group.id} className="flex-1 cursor-pointer">
                      <p className="font-medium text-foreground">{group.name}</p>
                      <p className="text-sm text-muted-foreground">{group.members.length} members</p>
                    </Label>
                  </div>
                ))}
              </RadioGroup>
            )}
            <div className="flex justify-end pt-4">
              <Button 
                onClick={() => setStep(2)} 
                disabled={!canProceedStep1}
                className="rounded-full gap-2"
                data-testid="step1-next-btn"
              >
                Next <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Step 2: Date Selection */}
      {step === 2 && (
        <Card className="bg-card border-border">
          <CardHeader>
            <CardTitle className="text-xl flex items-center gap-2">
              <CalendarIcon className="h-5 w-5" /> Date Selection
            </CardTitle>
            <CardDescription>
              Set a fixed date or create a poll
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <RadioGroup value={dateSelectionType} onValueChange={setDateSelectionType}>
              <div className="grid grid-cols-2 gap-4">
                <div 
                  className={cn(
                    "p-4 rounded-lg border cursor-pointer transition-colors",
                    dateSelectionType === 'fixed' ? "border-primary bg-primary/10" : "border-border"
                  )}
                  onClick={() => setDateSelectionType('fixed')}
                >
                  <RadioGroupItem value="fixed" id="date-fixed" className="sr-only" />
                  <Label htmlFor="date-fixed" className="cursor-pointer">
                    <p className="font-medium text-foreground">Fixed Date</p>
                    <p className="text-sm text-muted-foreground">Set a specific date</p>
                  </Label>
                </div>
                <div 
                  className={cn(
                    "p-4 rounded-lg border cursor-pointer transition-colors",
                    dateSelectionType === 'poll' ? "border-primary bg-primary/10" : "border-border"
                  )}
                  onClick={() => setDateSelectionType('poll')}
                >
                  <RadioGroupItem value="poll" id="date-poll" className="sr-only" />
                  <Label htmlFor="date-poll" className="cursor-pointer">
                    <p className="font-medium text-foreground">Date Poll</p>
                    <p className="text-sm text-muted-foreground">Let members vote</p>
                  </Label>
                </div>
              </div>
            </RadioGroup>

            {dateSelectionType === 'fixed' ? (
              <div className="space-y-2">
                <Label>
                  Select Date
                  {fixedDate && (
                    <span className="ml-2 text-primary font-semibold">{format(fixedDate, 'EEE, MMM d')}</span>
                  )}
                </Label>
                <Calendar
                  mode="single"
                  selected={fixedDate}
                  onSelect={setFixedDate}
                  disabled={(date) => date < new Date(new Date().setHours(0, 0, 0, 0))}
                  className="rounded-lg border border-border w-full"
                  classNames={{
                    months: "w-full",
                    month: "w-full",
                    table: "w-full border-collapse",
                    head_row: "flex w-full",
                    head_cell: "text-muted-foreground flex-1 font-normal text-sm text-center",
                    row: "flex w-full mt-1",
                    cell: "flex-1 relative p-0 text-center focus-within:relative focus-within:z-20 [&:has([aria-selected])]:bg-primary/20 [&:has([aria-selected])]:rounded-md",
                    day: "w-full h-10 p-0 font-normal aria-selected:opacity-100 rounded-md text-base",
                    day_selected: "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground",
                    day_today: "bg-accent text-accent-foreground font-bold",
                    day_disabled: "text-muted-foreground opacity-30",
                    day_outside: "text-muted-foreground opacity-40",
                  }}
                  data-testid="fixed-date-picker"
                />
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <Label>
                    Tap the days to add them to the poll
                    {selectedDates.length > 0 && (
                      <span className="ml-2 text-primary font-semibold">{selectedDates.length} selected</span>
                    )}
                  </Label>
                  <div className="flex items-center gap-2">
                    {[
                      { label: 'Current Week', getDays: getRemainingCurrentWeek },
                      { label: 'Next Week',    getDays: getNextWeek },
                    ].map(({ label, getDays }) => {
                      const days = getDays();
                      const keys = days.map(d => format(d, 'yyyy-MM-dd'));
                      const existingKeys = selectedDates.map(d => format(d, 'yyyy-MM-dd'));
                      const allSelected = keys.every(k => existingKeys.includes(k));
                      return (
                        <button
                          key={label}
                          type="button"
                          onClick={() => {
                            if (allSelected) {
                              setSelectedDates(selectedDates.filter(d => !keys.includes(format(d, 'yyyy-MM-dd'))));
                            } else {
                              const merged = [...selectedDates];
                              days.forEach(d => {
                                if (!existingKeys.includes(format(d, 'yyyy-MM-dd'))) merged.push(d);
                              });
                              setSelectedDates(merged);
                            }
                          }}
                          className={cn(
                            "px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors shrink-0",
                            allSelected
                              ? "bg-primary/20 border-primary text-primary"
                              : "border-border text-muted-foreground hover:border-primary/50 hover:text-foreground"
                          )}
                        >
                          {label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Multi-select calendar — full width, touch-friendly */}
                <Calendar
                  mode="multiple"
                  selected={selectedDates}
                  onSelect={setSelectedDates}
                  disabled={(date) => date < new Date(new Date().setHours(0,0,0,0))}
                  className="rounded-lg border border-border w-full"
                  classNames={{
                    months: "w-full",
                    month: "w-full",
                    table: "w-full border-collapse",
                    head_row: "flex w-full",
                    head_cell: "text-muted-foreground flex-1 font-normal text-sm text-center",
                    row: "flex w-full mt-1",
                    cell: "flex-1 relative p-0 text-center focus-within:relative focus-within:z-20 [&:has([aria-selected])]:bg-primary/20 [&:has([aria-selected])]:rounded-md",
                    day: "w-full h-10 p-0 font-normal aria-selected:opacity-100 rounded-md text-base",
                    day_selected: "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground",
                    day_today: "bg-accent text-accent-foreground font-bold",
                    day_disabled: "text-muted-foreground opacity-30",
                    day_outside: "text-muted-foreground opacity-40",
                  }}
                  data-testid="date-poll-calendar"
                />

                {/* Selected dates list with optional time */}
                {selectedDates.length > 0 && (
                  <div className="space-y-2 pt-2">
                    <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
                      Set optional times
                    </p>
                    {[...selectedDates]
                      .sort((a, b) => a - b)
                      .map((date) => {
                        const key = format(date, 'yyyy-MM-dd');
                        return (
                          <div key={key} className="flex items-center gap-3 p-3 rounded-lg bg-secondary/50">
                            <div className="flex-1">
                              <p className="text-sm font-medium">{format(date, 'EEE, MMM d')}</p>
                            </div>
                            <Input
                              type="time"
                              value={dateTimes[key] || ''}
                              onChange={(e) => setDateTimes({ ...dateTimes, [key]: e.target.value })}
                              className="w-28 text-sm"
                            />
                            <Button
                              variant="ghost"
                              size="icon"
                              className="text-destructive h-8 w-8 shrink-0"
                              onClick={() => {
                                setSelectedDates(selectedDates.filter(d => format(d, 'yyyy-MM-dd') !== key));
                                const { [key]: _, ...rest } = dateTimes;
                                setDateTimes(rest);
                              }}
                            >
                              <X className="h-4 w-4" />
                            </Button>
                          </div>
                        );
                      })}
                  </div>
                )}
              </div>
            )}

            <div className="flex justify-between pt-4">
              <Button
                variant="outline"
                onClick={() => skipGroupStep ? (preselectedGroup ? navigate(`/groups/${preselectedGroup}`) : navigate('/sessions/create')) : setStep(1)}
                className="rounded-full gap-2"
              >
                <ArrowLeft className="h-4 w-4" /> Back
              </Button>
              <Button
                onClick={() => setStep(3)}
                disabled={!canProceedStep2}
                className="rounded-full gap-2"
                data-testid="step2-next-btn"
              >
                Next <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Step 3: Game Selection */}
      {step === 3 && (
        <Card className="bg-card border-border">
          <CardHeader>
            <CardTitle className="text-xl flex items-center gap-2">
              <Dice6 className="h-5 w-5" /> Game Selection
            </CardTitle>
            <CardDescription>
              Choose a game or let members vote
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="flex gap-4">
              <div className="flex-1">
                <Label className="mb-2 block">Game Source</Label>
                <Select value={gameSource} onValueChange={setGameSource}>
                  <SelectTrigger data-testid="game-source-select">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="creator">My Library Only</SelectItem>
                    <SelectItem value="group">All Group Members</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            <RadioGroup value={gameSelectionType} onValueChange={setGameSelectionType}>
              <div className="grid grid-cols-2 gap-4">
                <div 
                  className={cn(
                    "p-4 rounded-lg border cursor-pointer transition-colors",
                    gameSelectionType === 'fixed' ? "border-primary bg-primary/10" : "border-border"
                  )}
                  onClick={() => setGameSelectionType('fixed')}
                >
                  <RadioGroupItem value="fixed" id="game-fixed" className="sr-only" />
                  <Label htmlFor="game-fixed" className="cursor-pointer">
                    <p className="font-medium text-foreground">Single Game</p>
                    <p className="text-sm text-muted-foreground">Pick one game</p>
                  </Label>
                </div>
                <div 
                  className={cn(
                    "p-4 rounded-lg border cursor-pointer transition-colors",
                    gameSelectionType === 'poll' ? "border-primary bg-primary/10" : "border-border"
                  )}
                  onClick={() => setGameSelectionType('poll')}
                >
                  <RadioGroupItem value="poll" id="game-poll" className="sr-only" />
                  <Label htmlFor="game-poll" className="cursor-pointer">
                    <p className="font-medium text-foreground">Game Poll</p>
                    <p className="text-sm text-muted-foreground">Let members vote</p>
                  </Label>
                </div>
              </div>
            </RadioGroup>

            {availableGames.length === 0 ? (
              <div className="text-center py-8">
                <Dice6 className="h-12 w-12 mx-auto text-muted-foreground mb-3" />
                <p className="text-muted-foreground mb-4">No games available</p>
                <Button onClick={() => navigate('/library')} className="rounded-full">
                  Add Games to Library
                </Button>
              </div>
            ) : (
              <div className="space-y-3">
                {/* ── Shared 3-column header ── */}
                <div className="flex items-center gap-20 flex-wrap">
                  {/* Col 1: label */}
                  <span className="text-sm font-medium text-foreground shrink-0">
                    {gameSelectionType === 'poll'
                      ? `Select Games${selectedGameIds.length > 0 ? ` (${selectedGameIds.length})` : ''}`
                      : 'Select Game'}
                  </span>

                  {/* Col 2: Best-in filters */}
                  {groupSize > 0 && (
                    <div className="flex items-center gap-1.5 flex-wrap flex-1">
                      <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground shrink-0">Best in</span>
                      {Array.from({ length: groupSize }, (_, i) => i + 1).map(n => {
                        const active = playerFilters.includes(n);
                        return (
                          <button
                            key={n}
                            type="button"
                            onClick={() => setPlayerFilters(
                              active ? playerFilters.filter(x => x !== n) : [...playerFilters, n]
                            )}
                            className={cn(
                              "h-10 w-10 rounded-full text-sm font-semibold border transition-colors shrink-0",
                              active
                                ? "bg-purple-500/30 border-purple-400 text-purple-300"
                                : "border-border text-muted-foreground hover:border-purple-400/50 hover:text-foreground"
                            )}
                          >
                            {n}
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {/* Col 3: Sort toggles */}
                  <div className="flex items-center gap-1.5 shrink-0 ml-auto">
                    <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Sort:</span>
                    <button
                      type="button"
                      onClick={() => setSortBy(sortBy === 'weight' ? null : 'weight')}
                      className={cn(
                        "px-2.5 py-1 rounded-full text-xs font-semibold border transition-colors",
                        sortBy === 'weight'
                          ? "bg-yellow-500/20 border-yellow-400/70 text-yellow-300"
                          : "border-border text-muted-foreground hover:border-yellow-400/50 hover:text-foreground"
                      )}
                    >
                      Weight
                    </button>
                    <button
                      type="button"
                      onClick={() => setSortBy(sortBy === 'rating' ? null : 'rating')}
                      className={cn(
                        "px-2.5 py-1 rounded-full text-xs font-semibold border transition-colors",
                        sortBy === 'rating'
                          ? "bg-blue-500/20 border-blue-400/70 text-blue-300"
                          : "border-border text-muted-foreground hover:border-blue-400/50 hover:text-foreground"
                      )}
                    >
                      Rating
                    </button>
                  </div>
                </div>

                {/* ── Shared search ── */}
                <div className="relative">
                  <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                  <Input
                    placeholder="Search games..."
                    value={gameSearch}
                    onChange={(e) => setGameSearch(e.target.value)}
                    className="pl-9"
                  />
                </div>

                {/* ── Game list ── */}
                <div className="space-y-1 max-h-72 overflow-y-auto pr-1">
                  {(() => {
                    const pcStyle = (rec) => {
                      if (rec === 'Best') return 'bg-purple-500/20 border-purple-400/50 text-purple-300';
                      if (rec === 'Recommended') return 'bg-green-500/20 border-green-400/50 text-green-300';
                      return 'bg-red-500/20 border-red-400/50 text-red-300';
                    };
                    const expansionsByBggId = {};
                    for (const g of availableGames) {
                      if (g.subtype === 'boardgameexpansion' && g.parent_bgg_id) {
                        (expansionsByBggId[g.parent_bgg_id] ??= []).push(g);
                      }
                    }
                    const filtered = availableGames.filter(g => {
                      if (g.subtype === 'boardgameexpansion') return false;
                      if (!g.canonical_name.toLowerCase().includes(gameSearch.toLowerCase())) return false;
                      if (playerFilters.length > 0) {
                        return playerFilters.some(n => g.player_count?.[n] === 'Best');
                      }
                      return true;
                    });
                    const sorted = [...filtered].sort((a, b) => {
                      if (a.incompatible !== b.incompatible) return a.incompatible ? 1 : -1;
                      if (sortBy === 'weight') {
                        if (a.weight == null && b.weight == null) return 0;
                        if (a.weight == null) return 1;
                        if (b.weight == null) return -1;
                        return b.weight - a.weight;
                      }
                      if (sortBy === 'rating') {
                        if (a.average_rating == null && b.average_rating == null) return 0;
                        if (a.average_rating == null) return 1;
                        if (b.average_rating == null) return -1;
                        return b.average_rating - a.average_rating;
                      }
                      return a.canonical_name.localeCompare(b.canonical_name);
                    });

                    return sorted.map((game) => {
                      const gameExpansions = expansionsByBggId[game.bgg_id] || [];
                      const isExpOpen = openExpansions.has(game.id);
                      const toggleExpOpen = (e) => {
                        e.stopPropagation();
                        setOpenExpansions(prev => {
                          const next = new Set(prev);
                          if (next.has(game.id)) next.delete(game.id); else next.add(game.id);
                          return next;
                        });
                      };
                      const expToggleBtn = gameExpansions.length > 0 ? (
                        <button
                          onClick={toggleExpOpen}
                          className="self-center shrink-0 h-5 w-5 rounded-full border border-border flex items-center justify-center text-muted-foreground hover:border-primary hover:text-primary transition-colors"
                        >
                          {isExpOpen ? <Minus className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                        </button>
                      ) : null;

                      const pcEntries = game.player_count
                        ? Object.entries(game.player_count).sort((a, b) => Number(a[0]) - Number(b[0]))
                        : [];
                      const ownerChips = game.owners?.map(o => (
                        <span
                          key={o.user_id}
                          className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full shrink-0"
                          style={{
                            backgroundColor: o.preferred_color ? `${o.preferred_color}33` : 'hsl(var(--secondary))',
                            color: o.preferred_color ?? 'hsl(var(--muted-foreground))',
                            border: `1px solid ${o.preferred_color ? `${o.preferred_color}66` : 'hsl(var(--border))'}`,
                          }}
                        >
                          {o.is_me ? 'Owned' : `@${o.nickname}`}
                        </span>
                      ));
                      const badges = (
                        <div className="flex items-center gap-1">
                          {game.weight != null && (() => {
                            const wc = weightColor(game.weight);
                            return (
                              <div className="flex flex-col items-center rounded-lg px-2.5 py-1.5 min-w-[2.5rem]" style={{ backgroundColor: `${wc}22` }}>
                                <span className="text-base font-bold leading-none" style={{ color: wc }}>{game.weight.toFixed(1)}</span>
                                <span className="text-[9px] font-semibold uppercase tracking-wide" style={{ color: `${wc}99` }}>Weight</span>
                              </div>
                            );
                          })()}
                          {game.average_rating != null && (() => {
                            const rc = ratingColor(game.average_rating);
                            return (
                              <div className="flex flex-col items-center rounded-lg px-2.5 py-1.5 min-w-[2.5rem]" style={{ backgroundColor: `${rc}22` }}>
                                <span className="text-base font-bold leading-none" style={{ color: rc }}>{game.average_rating.toFixed(1)}</span>
                                <span className="text-[9px] font-semibold uppercase tracking-wide" style={{ color: `${rc}99` }}>Avg.Rat.</span>
                              </div>
                            );
                          })()}
                        </div>
                      );
                      const thumbnail = game.image_url ? (
                        <img src={game.image_url} alt="" className="h-10 w-10 rounded object-cover shrink-0 self-center" />
                      ) : (
                        <div className="h-10 w-10 rounded bg-secondary flex items-center justify-center shrink-0 self-center">
                          <Dice6 className="h-5 w-5 text-muted-foreground" />
                        </div>
                      );
                      const infoCol = (
                        <div className="flex-1 min-w-0 flex flex-col justify-center gap-0.5">
                          <div className="flex items-center gap-2 flex-wrap">
                            <p className="font-medium text-foreground text-sm leading-tight">{game.canonical_name}</p>
                            {game.playing_time && (
                              <span className="flex items-center gap-1 text-xs text-muted-foreground shrink-0">
                                <Clock className="h-3 w-3" />{game.playing_time}min
                              </span>
                            )}
                            {ownerChips}
                          </div>
                          {pcEntries.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {pcEntries.map(([n, rec]) => (
                                <span key={n} className={cn("h-5 w-5 rounded-full text-[10px] font-semibold flex items-center justify-center border", pcStyle(rec))}>
                                  {n}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      );

                      const expansionRows = isExpOpen ? gameExpansions.map(exp => {
                        const expChecked = (selectedExpansionsByGame[game.id] || new Set()).has(exp.id);
                        const toggleExp = () => {
                          setSelectedExpansionsByGame(prev => {
                            const set = new Set(prev[game.id] || []);
                            if (set.has(exp.id)) set.delete(exp.id); else set.add(exp.id);
                            return { ...prev, [game.id]: set };
                          });
                        };
                        return (
                          <div
                            key={exp.id}
                            onClick={(e) => { e.stopPropagation(); toggleExp(); }}
                            className={cn(
                              "ml-8 flex items-center gap-3 p-2 rounded-lg border transition-colors cursor-pointer",
                              expChecked ? "border-primary/50 bg-primary/5" : "border-border hover:bg-secondary/50"
                            )}
                          >
                            <Checkbox
                              checked={expChecked}
                              onCheckedChange={toggleExp}
                              onClick={(e) => e.stopPropagation()}
                              className="self-center shrink-0"
                            />
                            {exp.image_url
                              ? <img src={exp.image_url} alt="" className="h-8 w-8 rounded object-cover shrink-0" />
                              : <div className="h-8 w-8 rounded bg-secondary flex items-center justify-center shrink-0"><Dice6 className="h-4 w-4 text-muted-foreground" /></div>
                            }
                            <p className="flex-1 min-w-0 text-sm font-medium text-foreground truncate">{exp.canonical_name}</p>
                          </div>
                        );
                      }) : null;

                      if (gameSelectionType === 'fixed') {
                        const selected = fixedGameId === game.id;
                        return (
                          <React.Fragment key={game.id}>
                            <div
                              onClick={() => handleFixedGameSelect(game)}
                              className={cn(
                                "flex items-stretch gap-3 p-3 rounded-lg border transition-colors",
                                game.incompatible
                                  ? "border-border opacity-40 cursor-not-allowed"
                                  : selected
                                    ? "border-primary bg-primary/10 cursor-pointer"
                                    : "border-border hover:bg-secondary/50 cursor-pointer"
                              )}
                              data-testid="fixed-game-select"
                            >
                              {expToggleBtn}
                              {thumbnail}
                              {infoCol}
                              <div className="shrink-0 flex flex-col items-end gap-1 self-center">
                                {badges}
                                {selected && <Check className="h-4 w-4 text-primary" />}
                              </div>
                            </div>
                            {expansionRows}
                          </React.Fragment>
                        );
                      } else {
                        const selected = selectedGameIds.includes(game.id);
                        return (
                          <React.Fragment key={game.id}>
                            <div
                              onClick={() => !game.incompatible && handleGameToggle(game)}
                              className={cn(
                                "flex items-stretch gap-3 p-3 rounded-lg border transition-colors",
                                game.incompatible
                                  ? "border-border opacity-40 cursor-not-allowed"
                                  : selected
                                    ? "border-primary bg-primary/10 cursor-pointer"
                                    : "border-border hover:bg-secondary/50 cursor-pointer"
                              )}
                            >
                              <Checkbox
                                checked={selected}
                                onCheckedChange={() => !game.incompatible && handleGameToggle(game)}
                                onClick={(e) => e.stopPropagation()}
                                className="self-center shrink-0"
                              />
                              {expToggleBtn}
                              {thumbnail}
                              {infoCol}
                              <div className="shrink-0 flex items-center self-center">
                                {badges}
                              </div>
                            </div>
                            {expansionRows}
                          </React.Fragment>
                        );
                      }
                    });
                  })()}
                </div>
              </div>
            )}

            <div className="flex justify-between pt-4">
              <Button 
                variant="outline" 
                onClick={() => setStep(2)}
                className="rounded-full gap-2"
              >
                <ArrowLeft className="h-4 w-4" /> Back
              </Button>
              <Button 
                onClick={() => setStep(4)} 
                disabled={!canProceedStep3}
                className="rounded-full gap-2"
                data-testid="step3-next-btn"
              >
                Next <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Step 4: Review & Create */}
      {step === 4 && (
        <Card className="bg-card border-border">
          <CardHeader>
            <CardTitle className="text-xl flex items-center gap-2">
              <Check className="h-5 w-5" /> Review & Create
            </CardTitle>
            <CardDescription>
              Review your session details before creating
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            {/* Summary */}
            <div className="space-y-4">
              <div className="p-4 rounded-lg bg-secondary/50">
                <p className="text-sm text-muted-foreground">Group</p>
                <p className="font-medium text-foreground">
                  {groups.find(g => g.id === selectedGroup)?.name}
                </p>
              </div>
              
              <div className="p-4 rounded-lg bg-secondary/50">
                <p className="text-sm text-muted-foreground">Date</p>
                <p className="font-medium text-foreground">
                  {dateSelectionType === 'fixed' 
                    ? (fixedDate ? format(fixedDate, "PPP") : 'Not set')
                    : `Poll with ${selectedDates.length} options`}
                </p>
              </div>
              
              <div className="p-4 rounded-lg bg-secondary/50">
                <p className="text-sm text-muted-foreground">Game</p>
                <p className="font-medium text-foreground">
                  {gameSelectionType === 'fixed' 
                    ? (availableGames.find(g => g.id === fixedGameId)?.canonical_name || 'Not set')
                    : `Poll with ${selectedGameIds.length} options`}
                </p>
              </div>
            </div>

            {/* Optional Deadline */}
            <div className="space-y-2">
              <Label>
                Response Deadline (Optional)
                {deadline && (
                  <span className="ml-2 text-primary font-semibold">{format(deadline, 'EEE, MMM d')}</span>
                )}
              </Label>
              <Calendar
                mode="single"
                selected={deadline}
                onSelect={setDeadline}
                disabled={(date) => date < new Date(new Date().setHours(0, 0, 0, 0))}
                className="rounded-lg border border-border w-full"
                classNames={{
                  months: "w-full",
                  month: "w-full",
                  table: "w-full border-collapse",
                  head_row: "flex w-full",
                  head_cell: "text-muted-foreground flex-1 font-normal text-sm text-center",
                  row: "flex w-full mt-1",
                  cell: "flex-1 relative p-0 text-center focus-within:relative focus-within:z-20 [&:has([aria-selected])]:bg-primary/20 [&:has([aria-selected])]:rounded-md",
                  day: "w-full h-10 p-0 font-normal aria-selected:opacity-100 rounded-md text-base",
                  day_selected: "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground",
                  day_today: "bg-accent text-accent-foreground font-bold",
                  day_disabled: "text-muted-foreground opacity-30",
                  day_outside: "text-muted-foreground opacity-40",
                }}
              />
            </div>

            <div className="flex justify-between pt-4">
              <Button 
                variant="outline" 
                onClick={() => setStep(3)}
                className="rounded-full gap-2"
              >
                <ArrowLeft className="h-4 w-4" /> Back
              </Button>
              <Button 
                onClick={handleSubmit}
                disabled={creating}
                className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2"
                data-testid="create-session-submit-btn"
              >
                {creating ? 'Creating...' : 'Create Session'}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export default CreateSessionPage;
