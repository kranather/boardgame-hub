import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Button } from '../components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Plus } from 'lucide-react';
import { SessionsCalendarView, isSessionPast } from '../components/SessionsCalendarView';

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

  const activeSessions = sessions.filter(s =>
    s.status === 'proposed' ||
    s.status === 'voting' ||
    s.status === 'tie_break' ||
    (s.status === 'closed' && !isSessionPast(s))
  );
  const closedSessions = sessions.filter(s => s.status === 'closed' && isSessionPast(s));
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
          <SessionsCalendarView
            sessions={activeSessions}
            groups={groups}
            emptyTitle="No Active Sessions"
            emptyDescription="Create a new session to start planning your next game night."
          />
        </TabsContent>

        <TabsContent value="closed" className="mt-6">
          <SessionsCalendarView
            sessions={closedSessions}
            groups={groups}
            emptyTitle="No Completed Sessions"
            emptyDescription="Your past game nights will appear here."
          />
        </TabsContent>

        <TabsContent value="cancelled" className="mt-6">
          <SessionsCalendarView
            sessions={cancelledSessions}
            groups={groups}
            emptyTitle="No Cancelled Sessions"
            emptyDescription="Cancelled sessions will appear here."
          />
        </TabsContent>
      </Tabs>
    </div>
  );
};

export default GameSessionsPage;
