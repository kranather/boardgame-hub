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
import { ArrowLeft, ArrowRight, Calendar as CalendarIcon, Clock, Dice6, Users, Plus, Minus, X, Check, Search } from 'lucide-react';
import GameRichItem from '../components/GameRichItem';
import { format, startOfDay } from 'date-fns';
import { cn } from '../lib/utils';
import { gamesFromAvailableResponse } from '../lib/availableGames';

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


const getWeekStartsOn = () => {
  try {
    const firstDay = new Intl.Locale(navigator.language).weekInfo?.firstDay ?? 1;
    return firstDay === 7 ? 0 : firstDay;
  } catch {
    return 1;
  }
};
const WEEK_STARTS_ON = getWeekStartsOn();

const formatTime = (timeStr) => {
  if (!timeStr) return '';
  try {
    const [h, m] = timeStr.split(':').map(Number);
    const d = new Date();
    d.setHours(h, m, 0, 0);
    return new Intl.DateTimeFormat(navigator.language, { hour: 'numeric', minute: '2-digit' }).format(d);
  } catch {
    return timeStr;
  }
};

const TIME_HOURS = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
const TIME_MINUTES = ['00', '05', '10', '15', '20', '25', '30', '35', '40', '45', '50', '55'];

const TimeInput = ({ value, onChange }) => {
  const [h = '', m = ''] = value ? value.split(':') : [];
  return (
    <div className="flex items-center gap-1">
      <Select value={h} onValueChange={(val) => onChange(`${val}:${m || '00'}`)}>
        <SelectTrigger className="w-[4.5rem] h-8 text-sm px-2">
          <SelectValue placeholder="HH" />
        </SelectTrigger>
        <SelectContent>
          {TIME_HOURS.map(hh => <SelectItem key={hh} value={hh}>{hh}</SelectItem>)}
        </SelectContent>
      </Select>
      <span className="text-muted-foreground font-bold text-sm">:</span>
      <Select value={m} onValueChange={(val) => onChange(`${h || '12'}:${val}`)}>
        <SelectTrigger className="w-[4.5rem] h-8 text-sm px-2">
          <SelectValue placeholder="MM" />
        </SelectTrigger>
        <SelectContent>
          {TIME_MINUTES.map(mm => <SelectItem key={mm} value={mm}>{mm}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
};

export const CreateSessionPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const preselectedGroup = searchParams.get('group');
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
    Promise.all(
      currentGroup.members.map(async (m) => {
        try {
          const res = await api().get(`/users/${m.user_id}`);
          return { ...m, ...res.data };
        } catch {
          return { ...m, display_name: null };
        }
      })
    ).then(details => {
      setGroupMemberDetails(details);
      setSelectedParticipants(details.map(d => d.user_id));
    });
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
      navigate(`/sessions/${response.data.id}`);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to create session');
    } finally {
      setCreating(false);
    }
  };

  const stepLabels = ['Group', 'Participants', 'Date', 'Games', 'Review'];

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
            Step {step} of 5 — {stepLabels[step - 1]}
          </p>
        </div>
      </div>

      {/* Progress */}
      <div className="flex items-center gap-1 sm:gap-2">
        {[1, 2, 3, 4, 5].map((s) => {
          const isCurrent = s === step;
          const isCompleted = s < step;
          const isReachable = s <= maxReachedStep && s !== step;
          const isClickable = isReachable;

          return (
            <button
              key={s}
              type="button"
              disabled={!isClickable}
              onClick={() => isClickable && setStep(s)}
              className={cn(
                "flex-1 flex flex-col items-center gap-1 group",
                isClickable ? "cursor-pointer" : "cursor-default"
              )}
            >
              <div
                className={cn(
                  "w-full h-2 rounded-full transition-colors",
                  isCurrent && "bg-primary",
                  isCompleted && "bg-primary",
                  isReachable && !isCompleted && "bg-primary/30",
                  !isCurrent && !isCompleted && !isReachable && "bg-secondary",
                  isClickable && "group-hover:bg-primary/50"
                )}
              />
              <span
                className={cn(
                  "text-[10px] sm:text-xs transition-colors",
                  isCurrent && "text-foreground font-medium",
                  isCompleted && "text-foreground",
                  isReachable && !isCompleted && "text-primary/70",
                  !isCurrent && !isCompleted && !isReachable && "text-muted-foreground",
                  isClickable && "group-hover:text-foreground"
                )}
              >
                {stepLabels[s - 1]}
              </span>
            </button>
          );
        })}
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

      {/* Step 2: Select Participants */}
      {step === 2 && (
        <Card className="bg-card border-border">
          <CardHeader>
            <CardTitle className="text-xl flex items-center gap-2">
              <Users className="h-5 w-5" /> Select Participants
            </CardTitle>
            <CardDescription>
              Choose who to invite — all members selected by default
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {groupMemberDetails.length === 0 ? (
              <div className="flex items-center justify-center py-8">
                <div className="animate-spin rounded-full h-6 w-6 border-2 border-primary border-t-transparent" />
              </div>
            ) : (
              <div className="space-y-2">
                {groupMemberDetails.map(member => {
                  const isSelected = selectedParticipants.includes(member.user_id);
                  const color = member.preferred_color || 'hsl(var(--primary))';
                  const initial = (member.display_name || member.nickname || '?')[0].toUpperCase();
                  const isMe = member.user_id === user?.id;
                  return (
                    <div
                      key={member.user_id}
                      className={cn(
                        "flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
                        isSelected ? "border-primary bg-primary/10" : "border-border hover:bg-secondary/50"
                      )}
                      onClick={() => setSelectedParticipants(prev =>
                        isSelected ? prev.filter(id => id !== member.user_id) : [...prev, member.user_id]
                      )}
                    >
                      <Checkbox checked={isSelected} onCheckedChange={() => {}} className="pointer-events-none shrink-0" />
                      {member.avatar_url ? (
                        <img src={member.avatar_url} alt="" className="h-8 w-8 rounded-full object-cover shrink-0" />
                      ) : (
                        <div
                          className="h-8 w-8 rounded-full flex items-center justify-center text-xs font-medium text-white shrink-0"
                          style={{ backgroundColor: color }}
                        >
                          {initial}
                        </div>
                      )}
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-foreground truncate">
                          {member.display_name || member.nickname}
                        </p>
                        {member.role === 'admin' && (
                          <p className="text-xs text-muted-foreground">Admin</p>
                        )}
                      </div>
                      {isMe && <span className="text-xs text-muted-foreground shrink-0">You</span>}
                    </div>
                  );
                })}
              </div>
            )}
            <div className="flex justify-between pt-4">
              <Button
                variant="outline"
                onClick={() => setStep(1)}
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

      {/* Step 3: Date Selection */}
      {step === 3 && (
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
              <div className="space-y-3">
                <Label>
                  Select Date
                  {fixedDate && (
                    <span className="ml-2 text-primary font-semibold">
                      {format(fixedDate, 'EEE, MMM d')}
                      {fixedTime && <span className="ml-1">• {formatTime(fixedTime)}</span>}
                    </span>
                  )}
                </Label>
                <Calendar
                  mode="single"
                  selected={fixedDate}
                  onSelect={setFixedDate}
                  weekStartsOn={WEEK_STARTS_ON}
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
                {fixedDate && (
                  showFixedTime ? (
                    <div className="flex items-center gap-2 p-3 rounded-lg bg-secondary/50">
                      <Clock className="h-4 w-4 text-muted-foreground shrink-0" />
                      <span className="text-sm flex-1">Game time</span>
                      <TimeInput value={fixedTime} onChange={setFixedTime} />
                      <button
                        type="button"
                        onClick={() => { setShowFixedTime(false); setFixedTime(''); }}
                        className="text-muted-foreground hover:text-foreground transition-colors"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setShowFixedTime(true)}
                      className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
                    >
                      <Clock className="h-4 w-4" /> Add time (optional)
                    </button>
                  )
                )}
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
                  weekStartsOn={WEEK_STARTS_ON}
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

                {/* Time controls (shown only when dates are selected) */}
                {selectedDates.length > 0 && (
                  <div className="space-y-3 pt-1">
                    {showGlobalPollTime ? (
                      <>
                        {/* Global time input */}
                        <div className="flex items-center gap-2 p-3 rounded-lg bg-secondary/50">
                          <Clock className="h-4 w-4 text-muted-foreground shrink-0" />
                          <span className="text-sm flex-1">Time for all days</span>
                          <TimeInput value={globalPollTime} onChange={setGlobalPollTime} />
                          <button
                            type="button"
                            onClick={() => { setShowGlobalPollTime(false); setGlobalPollTime(''); setShowPerDayTimes(false); }}
                            className="text-muted-foreground hover:text-foreground transition-colors"
                          >
                            <X className="h-4 w-4" />
                          </button>
                        </div>

                        {/* Compact date list (visible only when time section is open) */}
                        <div className="space-y-1">
                          {[...selectedDates].sort((a, b) => a - b).map((date) => {
                            const key = format(date, 'yyyy-MM-dd');
                            const perDayTime = dateTimes[key];
                            const displayTime = perDayTime || globalPollTime;
                            return (
                              <div key={key} className="flex items-center gap-2 px-3 py-2 rounded-lg bg-secondary/30">
                                <span className="text-sm flex-1">{format(date, 'EEE, MMM d')}</span>
                                {displayTime && (
                                  <span className="text-xs text-muted-foreground flex items-center gap-1">
                                    {formatTime(displayTime)}
                                    {perDayTime && <span className="text-primary">•</span>}
                                  </span>
                                )}
                                {showPerDayTimes && (
                                  <TimeInput
                                    value={perDayTime || ''}
                                    onChange={(val) => setDateTimes({ ...dateTimes, [key]: val || undefined })}
                                  />
                                )}
                                <button
                                  type="button"
                                  onClick={() => {
                                    setSelectedDates(selectedDates.filter(d => format(d, 'yyyy-MM-dd') !== key));
                                    const { [key]: _, ...rest } = dateTimes;
                                    setDateTimes(rest);
                                  }}
                                  className="text-destructive hover:text-destructive/80 transition-colors shrink-0"
                                >
                                  <X className="h-3.5 w-3.5" />
                                </button>
                              </div>
                            );
                          })}
                        </div>

                        {/* Per-day override toggle */}
                        <button
                          type="button"
                          onClick={() => setShowPerDayTimes(!showPerDayTimes)}
                          className="text-xs text-muted-foreground hover:text-foreground underline underline-offset-2 transition-colors"
                        >
                          {showPerDayTimes ? 'Hide per-day times' : 'Set different times per day'}
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setShowGlobalPollTime(true)}
                        className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
                      >
                        <Clock className="h-4 w-4" /> Set a time for all days (optional)
                      </button>
                    )}
                  </div>
                )}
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

      {/* Step 4: Game Selection */}
      {step === 4 && (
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
                {/* ── Filters row: Best-in + Sort ── */}
                <div className="flex items-center gap-2">
                  {groupSize > 0 && (
                    <div className="flex items-center gap-1.5 flex-1 min-w-0">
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
                              "h-7 w-7 rounded-full text-xs font-semibold border transition-colors shrink-0",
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

                {/* ── Label + Search ── */}
                <div className="space-y-1.5">
                  <span className="text-sm font-medium text-foreground">
                    {gameSelectionType === 'poll'
                      ? `Select Games${selectedGameIds.length > 0 ? ` (${selectedGameIds.length})` : ''}`
                      : 'Select Game'}
                  </span>
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                    <Input
                      placeholder="Search games..."
                      value={gameSearch}
                      onChange={(e) => setGameSearch(e.target.value)}
                      className="pl-9"
                    />
                  </div>
                </div>

                {/* ── Game list ── */}
                <div className="space-y-1 max-h-[60vh] overflow-y-auto overscroll-contain pr-1">
                  {(() => {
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


                      const expansionRows = isExpOpen ? gameExpansions.map(exp => {
                        const expChecked = (selectedExpansionsByGame[game.id] || new Set()).has(exp.id);
                        const toggleExp = () => {
                          setSelectedExpansionsByGame(prev => {
                            const set = new Set(prev[game.id] || []);
                            const adding = !set.has(exp.id);
                            if (adding) {
                              set.add(exp.id);
                              // Auto-select parent game
                              if (gameSelectionType === 'poll') {
                                if (!selectedGameIds.includes(game.id))
                                  setSelectedGameIds(ids => [...ids, game.id]);
                              } else {
                                setFixedGameId(game.id);
                              }
                            } else {
                              set.delete(exp.id);
                            }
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
                                "flex items-center gap-3 p-3 rounded-lg border transition-colors",
                                game.incompatible
                                  ? "border-border opacity-40 cursor-not-allowed"
                                  : selected
                                    ? "border-primary bg-primary/10 cursor-pointer"
                                    : "border-border hover:bg-secondary/50 cursor-pointer"
                              )}
                              data-testid="fixed-game-select"
                            >
                              {expToggleBtn}
                              <GameRichItem game={game} />
                              {selected && <Check className="h-4 w-4 text-primary shrink-0 self-center" />}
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
                                "flex items-center gap-3 p-3 rounded-lg border transition-colors",
                                game.incompatible
                                  ? "border-border opacity-40 cursor-not-allowed"
                                  : selected
                                    ? "border-primary bg-primary/10 cursor-pointer"
                                    : "border-border hover:bg-secondary/50 cursor-pointer"
                              )}
                            >
                              {expToggleBtn}
                              <GameRichItem game={game} />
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

            {/* ── Game Source toggle ── */}
            <div>
              {showGameSourcePicker ? (
                <div className="flex items-center gap-2">
                  <span className="text-sm text-muted-foreground flex-1">Game source</span>
                  <Select
                    value={gameSource}
                    onValueChange={(v) => { setGameSource(v); setShowGameSourcePicker(false); }}
                    data-testid="game-source-select"
                  >
                    <SelectTrigger className="w-48">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="creator">My Library Only</SelectItem>
                      <SelectItem value="group">All Group Members</SelectItem>
                    </SelectContent>
                  </Select>
                  <button
                    type="button"
                    onClick={() => setShowGameSourcePicker(false)}
                    className="text-muted-foreground hover:text-foreground transition-colors"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setShowGameSourcePicker(true)}
                  className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
                >
                  <Users className="h-4 w-4" />
                  {gameSource === 'group' ? 'All Group Members' : 'My Library Only'} · change
                </button>
              )}
            </div>

            <div className="flex justify-between pt-2">
              <Button
                variant="outline"
                onClick={() => setStep(3)}
                className="rounded-full gap-2"
              >
                <ArrowLeft className="h-4 w-4" /> Back
              </Button>
              <Button
                onClick={() => setStep(5)}
                disabled={!canProceedStep4}
                className="rounded-full gap-2"
                data-testid="step4-next-btn"
              >
                Next <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Step 5: Review & Create */}
      {step === 5 && (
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
                weekStartsOn={WEEK_STARTS_ON}
                defaultMonth={deadlineCalendarDefaultMonth}
                disabled={(date) => {
                  if (date < startOfDay(new Date())) return true;
                  if (latestSessionDateKey && format(date, 'yyyy-MM-dd') < latestSessionDateKey) return true;
                  return false;
                }}
                modifiers={{
                  proposedSessionDay: dateSelectionType === 'fixed'
                    ? (fixedDate ? [fixedDate] : [])
                    : selectedDates,
                }}
                modifiersClassNames={{
                  proposedSessionDay: 'ring-2 ring-inset ring-amber-400/70 text-amber-300 font-semibold rounded-md',
                }}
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
              <p className="text-xs text-muted-foreground flex items-center gap-2">
                <span className="inline-block h-3 w-3 rounded-sm ring-2 ring-inset ring-amber-400/70" />
                {dateSelectionType === 'fixed' ? 'Proposed session day' : 'Proposed poll days'}
              </p>
            </div>

            <div className="flex justify-between pt-4">
              <Button
                variant="outline"
                onClick={() => setStep(4)}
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
