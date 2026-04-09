import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Badge } from '../components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Calendar, Plus, Clock, Users, CheckCircle2, XCircle } from 'lucide-react';
import { format } from 'date-fns';

export const GameSessionsPage = () => {
  const { api } = useAuth();
  const [sessions, setSessions] = useState([]);
  const [groups, setGroups] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('active');

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [sessionsRes, groupsRes] = await Promise.all([
          api().get('/gamesessions?include_closed=true'),
          api().get('/playgroups'),
        ]);
        setSessions(sessionsRes.data);
        setGroups(groupsRes.data);
      } catch (error) {
        console.error('Failed to fetch sessions:', error);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, [api]);

  const activeSessions = sessions.filter(s => s.status === 'proposed' || s.status === 'voting');
  const closedSessions = sessions.filter(s => s.status === 'closed');
  const cancelledSessions = sessions.filter(s => s.status === 'cancelled');

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in" data-testid="gamesessions-page">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-foreground">Game Sessions</h1>
          <p className="text-muted-foreground mt-1">
            Manage and track your game nights
          </p>
        </div>
        <Link to="/sessions/create">
          <Button className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2" data-testid="create-session-btn">
            <Plus className="h-4 w-4" /> New Session
          </Button>
        </Link>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList>
          <TabsTrigger value="active" data-testid="active-tab">
            Active ({activeSessions.length})
          </TabsTrigger>
          <TabsTrigger value="closed" data-testid="closed-tab">
            Completed ({closedSessions.length})
          </TabsTrigger>
          <TabsTrigger value="cancelled" data-testid="cancelled-tab">
            Cancelled ({cancelledSessions.length})
          </TabsTrigger>
        </TabsList>

        <TabsContent value="active" className="mt-6">
          {activeSessions.length === 0 ? (
            <EmptyState 
              title="No Active Sessions"
              description="Create a new session to start planning your next game night."
            />
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
              {activeSessions.map((session, index) => (
                <SessionCard key={session.id} session={session} groups={groups} index={index} />
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="closed" className="mt-6">
          {closedSessions.length === 0 ? (
            <EmptyState 
              title="No Completed Sessions"
              description="Your past game nights will appear here."
            />
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
              {closedSessions.map((session, index) => (
                <SessionCard key={session.id} session={session} groups={groups} index={index} />
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="cancelled" className="mt-6">
          {cancelledSessions.length === 0 ? (
            <EmptyState 
              title="No Cancelled Sessions"
              description="Cancelled sessions will appear here."
            />
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
              {cancelledSessions.map((session, index) => (
                <SessionCard key={session.id} session={session} groups={groups} index={index} />
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
};

const EmptyState = ({ title, description }) => (
  <Card className="bg-card border-border">
    <CardContent className="flex flex-col items-center justify-center py-16">
      <Calendar className="h-16 w-16 text-muted-foreground mb-4" />
      <h3 className="text-xl font-semibold text-foreground mb-2">{title}</h3>
      <p className="text-muted-foreground text-center max-w-md mb-6">{description}</p>
      <Link to="/sessions/create">
        <Button className="rounded-full" data-testid="empty-create-btn">
          <Plus className="h-4 w-4 mr-2" /> Create Session
        </Button>
      </Link>
    </CardContent>
  </Card>
);

const SessionCard = ({ session, groups, index }) => {
  const group = groups.find(g => g.id === session.play_group_id);
  const statusColors = {
    proposed: 'status-proposed',
    voting: 'status-voting',
    closed: 'status-closed',
    cancelled: 'status-cancelled',
  };

  const acceptedCount = session.participants.filter(p => p.status === 'accepted').length;
  const pendingCount = session.participants.filter(p => p.status === 'pending').length;
  const declinedCount = session.participants.filter(p => p.status === 'declined').length;

  return (
    <Link to={`/sessions/${session.id}`}>
      <Card 
        className="bg-card border-border card-hover cursor-pointer h-full"
        style={{ animationDelay: `${index * 50}ms` }}
      >
        <CardHeader>
          <div className="flex items-start justify-between">
            <Badge variant="outline" className={`${statusColors[session.status]} border`}>
              {session.status}
            </Badge>
            <span className="text-xs text-muted-foreground">
              {format(new Date(session.created_at), 'MMM d, yyyy')}
            </span>
          </div>
          <CardTitle className="text-xl mt-3">{session.summary || group?.name || 'Game Session'}</CardTitle>
          <CardDescription>
            {session.final_date ? (
              <span className="flex items-center gap-1">
                <Clock className="h-4 w-4" />
                {format(new Date(session.final_date), 'MMMM d, yyyy')}
              </span>
            ) : session.date_selection_type === 'poll' ? (
              'Date pending vote'
            ) : (
              'Date to be determined'
            )}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center gap-4 text-sm">
            <span className="flex items-center gap-1 text-green-400">
              <CheckCircle2 className="h-4 w-4" />
              {acceptedCount}
            </span>
            {pendingCount > 0 && (
              <span className="flex items-center gap-1 text-yellow-400">
                <Clock className="h-4 w-4" />
                {pendingCount}
              </span>
            )}
            {declinedCount > 0 && (
              <span className="flex items-center gap-1 text-red-400">
                <XCircle className="h-4 w-4" />
                {declinedCount}
              </span>
            )}
            <span className="flex items-center gap-1 text-muted-foreground ml-auto">
              <Users className="h-4 w-4" />
              {session.participants.length}
            </span>
          </div>
        </CardContent>
      </Card>
    </Link>
  );
};

export default GameSessionsPage;
