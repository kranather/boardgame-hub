import { t } from 'i18next';
import { useTranslation } from 'react-i18next';
import { useState, useEffect, type ReactNode } from 'react';
import type { AppNotification, GameSession, PlayGroup } from '../lib/types';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Badge } from '../components/ui/badge';
import { Calendar, Users, Dice6, Plus, ArrowRight, Clock, CheckCircle2, XCircle } from 'lucide-react';
import { statusClass, statusLabel } from '../lib/sessionStatus';
import { formatDate } from '@/i18n/dates';

export const DashboardPage = () => {
  useTranslation(); // draws again when the language changes
  useTranslation(); // draws again when the language changes
  const { user, api } = useAuth();
  const [sessions, setSessions] = useState<GameSession[]>([]);
  const [groups, setGroups] = useState<PlayGroup[]>([]);
  const [notifications, setNotifications] = useState<AppNotification[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [sessionsRes, groupsRes, notificationsRes] = await Promise.all([
          api().get('/gamesessions?include_closed=false'),
          api().get('/playgroups'),
          api().get('/notifications?unread_only=true'),
        ]);
        setSessions(sessionsRes.data.slice(0, 5));
        setGroups(groupsRes.data);
        setNotifications(notificationsRes.data.slice(0, 5));
      } catch (error) {
        console.error('Failed to fetch dashboard data:', error);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, [api]);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in" data-testid="dashboard">
      {/* Welcome Section */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-foreground">
            {t('dashboard.welcome', { name: user?.display_name || user?.nickname })}
          </h1>
          <p className="text-muted-foreground mt-1">
            {t('dashboard.subtitle')}
          </p>
        </div>
        <Link to="/sessions/create">
          <Button className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2" data-testid="create-session-btn">
            <Plus className="h-4 w-4" /> {t('groupDetail.newSession')}
          </Button>
        </Link>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <StatCard 
          icon={<Users className="h-5 w-5" />}
          title={t('groups.title')}
          value={groups.length}
          description={t('dashboard.statGroups')}
          linkTo="/groups"
        />
        <StatCard 
          icon={<Calendar className="h-5 w-5" />}
          title={t('dashboard.activeSessions')}
          value={sessions.filter(s => s.status !== 'closed' && s.status !== 'cancelled').length}
          description={t('dashboard.statSessions')}
          linkTo="/sessions"
        />
        <StatCard 
          icon={<Dice6 className="h-5 w-5" />}
          title={t('notifications.title')}
          value={notifications.length}
          description="Unread messages"
          linkTo="/notifications"
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid lg:grid-cols-3 gap-6">
        {/* Upcoming Sessions - Takes 2 columns */}
        <div className="lg:col-span-2 space-y-6">
          <Card className="bg-card border-border card-hover">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="text-xl">{t('dashboard.upcoming')}</CardTitle>
                <CardDescription>{t('dashboard.upcomingHint')}</CardDescription>
              </div>
              <Link to="/sessions">
                <Button variant="ghost" size="sm" className="gap-1">
                  {t('dashboard.viewAll')} <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            </CardHeader>
            <CardContent>
              {sessions.length === 0 ? (
                <div className="text-center py-8">
                  <Calendar className="h-12 w-12 mx-auto text-muted-foreground mb-3" />
                  <p className="text-muted-foreground">{t('dashboard.noUpcoming')}</p>
                  <Link to="/sessions/create">
                    <Button className="mt-4 rounded-full" variant="outline" data-testid="empty-create-session-btn">
                      {t('dashboard.createFirst')}
                    </Button>
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  {sessions.map((session) => (
                    <SessionCard key={session.id} session={session} groups={groups} />
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Sidebar - Groups and Quick Actions */}
        <div className="space-y-6">
          {/* Play Groups */}
          <Card className="bg-card border-border card-hover">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="text-lg">{t('dashboard.yourGroups')}</CardTitle>
                <CardDescription>{t('dashboard.yourGroupsHint')}</CardDescription>
              </div>
              <Link to="/groups">
                <Button variant="ghost" size="sm">
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            </CardHeader>
            <CardContent>
              {groups.length === 0 ? (
                <div className="text-center py-6">
                  <Users className="h-10 w-10 mx-auto text-muted-foreground mb-2" />
                  <p className="text-sm text-muted-foreground">{t('dashboard.noGroups')}</p>
                  <Link to="/groups">
                    <Button className="mt-3 rounded-full" variant="outline" size="sm" data-testid="create-group-btn">
                      {t('groups.create')}
                    </Button>
                  </Link>
                </div>
              ) : (
                <div className="space-y-2">
                  {groups.slice(0, 5).map((group) => (
                    <Link 
                      key={group.id} 
                      to={`/groups/${group.id}`}
                      className="flex items-center justify-between p-3 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors"
                    >
                      <div className="flex items-center gap-3">
                        <div className="h-10 w-10 rounded-full bg-primary/20 flex items-center justify-center">
                          <Users className="h-5 w-5 text-primary" />
                        </div>
                        <div>
                          <p className="font-medium text-foreground">{group.name}</p>
                          <p className="text-xs text-muted-foreground">{t('groups.memberCount', { count: group.members.length })}</p>
                        </div>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Quick Actions */}
          <Card className="bg-card border-border card-hover">
            <CardHeader>
              <CardTitle className="text-lg">{t('dashboard.quick')}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <Link to="/sessions/create" className="block">
                <Button variant="outline" className="w-full justify-start gap-2" data-testid="quick-new-session-btn">
                  <Calendar className="h-4 w-4" /> {t('dashboard.quickSession')}
                </Button>
              </Link>
              <Link to="/groups" className="block">
                <Button variant="outline" className="w-full justify-start gap-2" data-testid="quick-new-group-btn">
                  <Users className="h-4 w-4" /> {t('dashboard.quickGroup')}
                </Button>
              </Link>
              <Link to="/library" className="block">
                <Button variant="outline" className="w-full justify-start gap-2" data-testid="quick-library-btn">
                  <Dice6 className="h-4 w-4" /> {t('dashboard.quickLibrary')}
                </Button>
              </Link>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
};

const StatCard = ({ icon, title, value, description, linkTo }: { icon: ReactNode; title: string; value: number; description: string; linkTo: string }) => (
  <Link to={linkTo}>
    <Card className="bg-card border-border card-hover cursor-pointer">
      <CardContent className="pt-6">
        <div className="flex items-center justify-between">
          <div className="h-12 w-12 rounded-lg bg-primary/10 flex items-center justify-center text-primary">
            {icon}
          </div>
          <span className="text-4xl font-bold text-foreground">{value}</span>
        </div>
        <div className="mt-4">
          <p className="font-medium text-foreground">{title}</p>
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>
      </CardContent>
    </Card>
  </Link>
);

const SessionCard = ({ session, groups }: { session: GameSession; groups: PlayGroup[] }) => {
  const group = groups.find(g => g.id === session.play_group_id);

  const acceptedCount = session.participants.filter(p => p.status === 'accepted').length;
  const pendingCount = session.participants.filter(p => p.status === 'pending').length;

  return (
    <Link to={`/sessions/${session.id}`}>
      <div className="p-4 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors">
        <div className="flex items-start justify-between mb-2">
          <div>
            <p className="font-medium text-foreground">{group?.name || t('dashboard.unknownGroup')}</p>
            <div className="flex items-center gap-2 mt-1">
              <Badge variant="outline" className={`${statusClass(session.status)} border`}>
                {statusLabel(session.status)}
              </Badge>
              {session.final_date && (
                <span className="text-xs text-muted-foreground flex items-center gap-1">
                  <Clock className="h-3 w-3" />
                  {formatDate(new Date(session.final_date), 'medium')}
                </span>
              )}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-4 text-sm text-muted-foreground">
          <span className="flex items-center gap-1">
            <CheckCircle2 className="h-4 w-4 text-green-500" />
            {t('dashboard.accepted', { count: acceptedCount })}
          </span>
          {pendingCount > 0 && (
            <span className="flex items-center gap-1">
              <XCircle className="h-4 w-4 text-yellow-500" />
              {t('dashboard.pending', { count: pendingCount })}
            </span>
          )}
        </div>
      </div>
    </Link>
  );
};

export default DashboardPage;
