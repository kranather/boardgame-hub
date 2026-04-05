import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Badge } from '../components/ui/badge';
import { Checkbox } from '../components/ui/checkbox';
import { Label } from '../components/ui/label';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from '../components/ui/alert-dialog';
import { toast } from 'sonner';
import { ArrowLeft, Calendar, Dice6, Users, CheckCircle2, XCircle, Clock, Ban, Check, X } from 'lucide-react';
import { format } from 'date-fns';
import { cn } from '../lib/utils';

const weightColor = (w) => {
  if (w <= 2) return '#4ade80';
  if (w <= 3) return '#facc15';
  return '#f87171';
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

  const fetchSession = async () => {
    try {
      const sessionRes = await api().get(`/gamesessions/${sessionId}`);
      setSession(sessionRes.data);
      
      // Fetch group
      const groupRes = await api().get(`/playgroups/${sessionRes.data.play_group_id}`);
      setGroup(groupRes.data);
      
      // Fetch participant details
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
      
      // Fetch game details if needed (base games + expansions)
      const gameIds = [];
      if (sessionRes.data.fixed_boardgame_id) {
        gameIds.push(sessionRes.data.fixed_boardgame_id);
      }
      if (sessionRes.data.fixed_expansion_ids) {
        sessionRes.data.fixed_expansion_ids.forEach(eid => gameIds.push(eid));
      }
      if (sessionRes.data.game_poll?.options) {
        sessionRes.data.game_poll.options.forEach(o => {
          gameIds.push(o.boardgame_id);
          (o.expansion_ids || []).forEach(eid => gameIds.push(eid));
        });
      }
      if (sessionRes.data.final_boardgame_id) {
        gameIds.push(sessionRes.data.final_boardgame_id);
      }
      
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
      
      // Set current user's votes if any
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
          if (v.expansion_ids?.length > 0) {
            expansionVotesInit[v.option_id] = new Set(v.expansion_ids);
          }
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
      toast.success(status === 'accepted' ? 'You\'re in!' : 'Response recorded');
      fetchSession();
    } catch (error) {
      toast.error('Failed to respond');
    }
  };

  const handleVoteDate = async () => {
    if (selectedDateOptions.size === 0) return;
    setVoting(true);
    try {
      await api().post(`/gamesessions/${sessionId}/vote/date`, { option_ids: [...selectedDateOptions] });
      toast.success('Vote recorded!');
      fetchSession();
    } catch (error) {
      toast.error('Failed to vote');
    } finally {
      setVoting(false);
    }
  };

  const handleVoteGame = async () => {
    if (selectedGameOptions.size === 0) return;
    setVoting(true);
    try {
      const expansionVotes = {};
      [...selectedGameOptions].forEach(optId => {
        const exps = selectedExpansionVotesByOption[optId];
        if (exps?.size > 0) expansionVotes[optId] = [...exps];
      });
      await api().post(`/gamesessions/${sessionId}/vote/game`, {
        option_ids: [...selectedGameOptions],
        ...(Object.keys(expansionVotes).length > 0 && { expansion_votes: expansionVotes }),
      });
      toast.success('Vote recorded!');
      fetchSession();
    } catch (error) {
      toast.error('Failed to vote');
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
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  };

  const toggleExpansionVote = (optionId, expansionId) => {
    // Selecting an expansion auto-selects the parent game option
    setSelectedGameOptions(prev => {
      if (prev.has(optionId)) return prev;
      const next = new Set(prev);
      next.add(optionId);
      return next;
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
  const canVote = session.status === 'voting' && currentParticipant?.status === 'accepted';
  const acceptedCount = participants.filter(p => p.status === 'accepted').length;

  const statusColors = {
    proposed: 'status-proposed',
    voting: 'status-voting',
    closed: 'status-closed',
    cancelled: 'status-cancelled',
  };

  return (
    <div className="space-y-8 animate-fade-in" data-testid="gamesession-detail">
      {/* Header */}
      <div className="flex items-start justify-between">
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
            <div className="flex items-center gap-3">
              <h1 className="text-3xl font-bold text-foreground">{group?.name}</h1>
              <Badge variant="outline" className={`${statusColors[session.status]} border`}>
                {session.status}
              </Badge>
            </div>
            <p className="text-muted-foreground mt-1">
              Created {format(new Date(session.created_at), 'MMMM d, yyyy')}
            </p>
          </div>
        </div>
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

      {/* Response Banner */}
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
        <div className="lg:col-span-2 space-y-6">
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
                      <Calendar className="h-5 w-5 text-primary" />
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

          {/* Date Selection */}
          <Card className="bg-card border-border">
            <CardHeader>
              <CardTitle className="text-xl flex items-center gap-2">
                <Calendar className="h-5 w-5" /> Date
              </CardTitle>
              <CardDescription>
                {session.date_selection_type === 'fixed' ? 'Fixed date' : 'Vote for your preferred date'}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {session.date_selection_type === 'fixed' ? (
                <div className="p-4 rounded-lg bg-secondary/50">
                  <p className="font-medium text-foreground">
                    {session.fixed_date ? format(new Date(session.fixed_date), 'EEEE, MMMM d, yyyy') : 'No date set'}
                  </p>
                </div>
              ) : session.date_poll ? (
                <div className="space-y-4">
                  <div className="space-y-2">
                    {session.date_poll.options.map((option) => {
                      const voteCount = session.date_poll.votes.filter(v => v.option_id === option.id).length;
                      const checked = selectedDateOptions.has(option.id);
                      return (
                        <div key={option.id} className="flex items-center justify-between p-3 rounded-lg bg-secondary/50">
                          <div className="flex items-center gap-3">
                            <Checkbox
                              id={`date-${option.id}`}
                              checked={checked}
                              onCheckedChange={() => canVote && toggleDateOption(option.id)}
                              disabled={!canVote}
                            />
                            <Label htmlFor={`date-${option.id}`} className="cursor-pointer">
                              {format(new Date(option.date), 'EEEE, MMMM d, yyyy')}
                              {option.time && ` at ${option.time}`}
                            </Label>
                          </div>
                          <Badge variant="secondary">{voteCount} vote{voteCount !== 1 ? 's' : ''}</Badge>
                        </div>
                      );
                    })}
                  </div>
                  {canVote && (
                    <Button
                      onClick={handleVoteDate}
                      disabled={selectedDateOptions.size === 0 || voting}
                      className="rounded-full"
                      data-testid="vote-date-btn"
                    >
                      {voting ? 'Voting...' : 'Submit Vote'}
                    </Button>
                  )}
                </div>
              ) : (
                <p className="text-muted-foreground">No date poll configured</p>
              )}
            </CardContent>
          </Card>

          {/* Game Selection */}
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
                                <Checkbox
                                  checked={expChecked}
                                  onCheckedChange={() => canVote && toggleExpansionVote(option.id, eid)}
                                  onClick={(e) => e.stopPropagation()}
                                  disabled={!canVote}
                                  className="self-center shrink-0"
                                />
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
                              {canVote && (
                                <Checkbox
                                  checked={checked}
                                  onCheckedChange={() => toggleGameOption(option.id)}
                                  onClick={(e) => e.stopPropagation()}
                                  className="self-center shrink-0"
                                />
                              )}
                              <GameRichItem game={game} acceptedCount={acceptedCount} voteCount={voteCount} />
                            </div>
                            {expansionSubList}
                          </div>
                        );
                      }

                      return (
                        <div key={option.id}>
                          <div className="flex items-center justify-between p-3 rounded-lg bg-secondary/50">
                            <div className="flex items-center gap-3">
                              <Checkbox
                                id={`game-${option.id}`}
                                checked={checked}
                                onCheckedChange={() => canVote && toggleGameOption(option.id)}
                                disabled={!canVote}
                              />
                              <Label htmlFor={`game-${option.id}`} className="cursor-pointer">
                                {game?.canonical_name || 'Unknown Game'}
                                {game?.playing_time && (
                                  <span className="text-muted-foreground ml-2">
                                    ({game.playing_time} min)
                                  </span>
                                )}
                              </Label>
                            </div>
                            <Badge variant="secondary">{voteCount} vote{voteCount !== 1 ? 's' : ''}</Badge>
                          </div>
                          {expansionSubList}
                        </div>
                      );
                    })}
                  </div>
                  {canVote && (
                    <Button
                      onClick={handleVoteGame}
                      disabled={selectedGameOptions.size === 0 || voting}
                      className="rounded-full"
                      data-testid="vote-game-btn"
                    >
                      {voting ? 'Voting...' : 'Submit Vote'}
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
        <div>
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
                    <div className="flex items-center gap-3">
                      <div className="h-8 w-8 rounded-full bg-primary/20 flex items-center justify-center">
                        <span className="text-xs font-medium text-primary">
                          {(participant.display_name || participant.nickname || '?')[0].toUpperCase()}
                        </span>
                      </div>
                      <div>
                        <p className="text-sm font-medium text-foreground">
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
    </div>
  );
};

const GameRichItem = ({ game, acceptedCount, voteCount }) => {
  const pcStyle = (rec) => {
    if (rec === 'Best') return 'bg-purple-500/20 border-purple-400/50 text-purple-300';
    if (rec === 'Recommended') return 'bg-green-500/20 border-green-400/50 text-green-300';
    return 'bg-red-500/20 border-red-400/50 text-red-300';
  };

  // Range: min_players..max_players (clamped to at least 1)
  const min = game.min_players ?? 1;
  const max = game.max_players ?? min;
  const range = Array.from({ length: Math.max(0, max - min + 1) }, (_, i) => min + i);

  return (
    <>
      {/* Thumbnail */}
      {game.image_url ? (
        <img src={game.image_url} alt="" className="h-12 w-12 rounded object-cover shrink-0 self-center" />
      ) : (
        <div className="h-12 w-12 rounded bg-secondary flex items-center justify-center shrink-0 self-center">
          <Dice6 className="h-6 w-6 text-muted-foreground" />
        </div>
      )}

      {/* Info */}
      <div className="flex-1 min-w-0 flex flex-col justify-center gap-1">
        <div className="flex items-center gap-2 flex-wrap">
          <p className="font-medium text-foreground text-sm leading-tight">{game.canonical_name}</p>
          {game.playing_time && (
            <span className="flex items-center gap-1 text-xs text-muted-foreground shrink-0">
              <Clock className="h-3 w-3" />{game.playing_time}min
            </span>
          )}
        </div>
        {range.length > 0 && (
          <div className="flex flex-wrap gap-1 items-center">
            {range.map((n) => {
              const rec = game.player_count?.[String(n)] ?? game.player_count?.[n];
              const isActive = n === acceptedCount;
              return (
                <span
                  key={n}
                  className={cn(
                    "rounded-full font-semibold flex items-center justify-center border transition-all",
                    rec ? pcStyle(rec) : "border-border text-muted-foreground",
                    isActive
                      ? "h-7 w-7 text-xs ring-2 ring-offset-1 ring-offset-card ring-primary"
                      : "h-5 w-5 text-[10px]"
                  )}
                >
                  {n}
                </span>
              );
            })}
          </div>
        )}
      </div>

      {/* Right: badges + vote count */}
      <div className="shrink-0 flex flex-col items-end gap-1 self-center">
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
        {voteCount != null && (
          <Badge variant="secondary" className="text-xs">{voteCount} vote{voteCount !== 1 ? 's' : ''}</Badge>
        )}
      </div>
    </>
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
