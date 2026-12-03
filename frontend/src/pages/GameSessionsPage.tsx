import { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Button } from '../components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Plus } from 'lucide-react';
import { SessionsCalendarView, isSessionPast } from '../components/SessionsCalendarView';
import { groupSessions } from '../lib/sessionStatus';

export const GameSessionsPage = () => {
  const { t } = useTranslation();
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

  const {
    active: activeSessions,
    closed: closedSessions,
    cancelled: cancelledSessions,
  } = groupSessions(sessions, isSessionPast);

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
          <h1 className="text-3xl font-bold text-foreground">{t('sessions.title')}</h1>
          <p className="text-muted-foreground mt-1">
            {t('sessions.subtitle')}
          </p>
        </div>
        <Link to="/sessions/create">
          <Button className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2" data-testid="create-session-btn">
            <Plus className="h-4 w-4" /> {t('groupDetail.newSession')}
          </Button>
        </Link>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList>
          <TabsTrigger value="active" data-testid="active-tab">
            {t('groupDetail.active', { count: activeSessions.length })}
          </TabsTrigger>
          <TabsTrigger value="closed" data-testid="closed-tab">
            {t('groupDetail.completed', { count: closedSessions.length })}
          </TabsTrigger>
          <TabsTrigger value="cancelled" data-testid="cancelled-tab">
            {t('groupDetail.cancelled', { count: cancelledSessions.length })}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="active" className="mt-6">
          <SessionsCalendarView
            sessions={activeSessions}
            groups={groups}
            emptyTitle={t('groupDetail.noActive')}
            emptyDescription={t('sessions.noActiveHint')}
          />
        </TabsContent>

        <TabsContent value="closed" className="mt-6">
          <SessionsCalendarView
            sessions={closedSessions}
            groups={groups}
            emptyTitle={t('groupDetail.noCompleted')}
            emptyDescription={t('sessions.noCompletedHint')}
          />
        </TabsContent>

        <TabsContent value="cancelled" className="mt-6">
          <SessionsCalendarView
            sessions={cancelledSessions}
            groups={groups}
            emptyTitle={t('groupDetail.noCancelled')}
            emptyDescription={t('sessions.noCancelledHint')}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
};

export default GameSessionsPage;
