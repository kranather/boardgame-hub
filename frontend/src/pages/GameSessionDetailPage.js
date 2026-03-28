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
      
      // Fetch game details if needed
      const gameIds = [];
      if (sessionRes.data.fixed_boardgame_id) {
        gameIds.push(sessionRes.data.fixed_boardgame_id);
      }
      if (sessionRes.data.game_poll?.options) {
        sessionRes.data.game_poll.options.forEach(o => gameIds.push(o.boardgame_id));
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
      await api().post(`/gamesessions/${sessionId}/vote/game`, { option_ids: [...selectedGameOptions] });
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
                <div className="p-4 rounded-lg bg-secondary/50">
                  <p className="font-medium text-foreground">
                    {session.fixed_boardgame_id && games[session.fixed_boardgame_id] 
                      ? games[session.fixed_boardgame_id].canonical_name 
                      : 'No game selected'}
                  </p>
                </div>
              ) : session.game_poll ? (
                <div className="space-y-4">
                  <div className="space-y-2">
                    {session.game_poll.options.map((option) => {
                      const game = games[option.boardgame_id];
                      const voteCount = session.game_poll.votes.filter(v => v.option_id === option.id).length;
                      const checked = selectedGameOptions.has(option.id);
                      return (
                        <div key={option.id} className="flex items-center justify-between p-3 rounded-lg bg-secondary/50">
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
