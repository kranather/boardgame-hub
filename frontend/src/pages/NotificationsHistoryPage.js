import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { format, formatDistanceToNow } from 'date-fns';
import { Bell } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent } from '../components/ui/card';
import { Badge } from '../components/ui/badge';

const TYPE_LABELS = {
  session_invite: 'Session invite',
  session_cancelled: 'Session cancelled',
  session_tie_break: 'Session tie-break',
  session_closed: 'Session scheduled',
  group_invite: 'Group invite',
  group_invite_response: 'Group invite response',
};

const targetPath = (notif) => {
  if (notif.data?.session_id) return `/sessions/${notif.data.session_id}`;
  if (notif.data?.group_id) return `/groups/${notif.data.group_id}`;
  return null;
};

export const NotificationsHistoryPage = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchNotifications = async () => {
      try {
        const response = await api().get('/notifications?limit=200');
        setNotifications(response.data);
      } catch (error) {
        console.error('Failed to fetch notifications:', error);
      } finally {
        setLoading(false);
      }
    };
    fetchNotifications();
  }, [api]);

  const openNotif = async (notif) => {
    const path = targetPath(notif);
    if (!path) return;
    if (!notif.read) {
      try {
        await api().patch(`/notifications/${notif.id}/read`);
        setNotifications(prev =>
          prev.map(n => (n.id === notif.id ? { ...n, read: true } : n))
        );
      } catch (error) {
        console.error('Failed to mark notification as read');
      }
    }
    navigate(path);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in" data-testid="notifications-history-page">
      <div>
        <h1 className="text-3xl font-bold text-foreground">Notifications</h1>
        <p className="text-muted-foreground mt-1">Your full notification history, newest first.</p>
      </div>

      {notifications.length === 0 ? (
        <Card className="bg-card border-border">
          <CardContent className="flex flex-col items-center justify-center py-16">
            <Bell className="h-16 w-16 text-muted-foreground mb-4" />
            <h3 className="text-xl font-semibold text-foreground mb-2">No notifications yet</h3>
            <p className="text-muted-foreground text-center max-w-md">
              When you receive invites, session updates, or other activity, they'll appear here.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {notifications.map((notif) => {
            const navigable = targetPath(notif) !== null;
            const createdAt = new Date(notif.created_at);
            return (
              <Card
                key={notif.id}
                onClick={navigable ? () => openNotif(notif) : undefined}
                className={[
                  'bg-card border-border transition-colors',
                  navigable ? 'cursor-pointer hover:bg-accent/40' : '',
                  notif.read ? 'opacity-70' : '',
                ].join(' ')}
                data-testid={`notification-${notif.id}`}
              >
                <CardContent className="p-4">
                  <div className="flex items-start gap-3">
                    <span
                      className={`mt-1.5 h-2 w-2 rounded-full shrink-0 ${
                        notif.read ? 'bg-transparent' : 'bg-primary'
                      }`}
                      aria-hidden
                    />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <Badge variant="outline" className="text-xs">
                          {TYPE_LABELS[notif.notification_type] || notif.notification_type}
                        </Badge>
                        <p className={`font-medium ${notif.read ? 'text-muted-foreground' : 'text-foreground'}`}>
                          {notif.title}
                        </p>
                      </div>
                      <p className="text-sm text-muted-foreground mt-1 break-words">
                        {notif.message}
                      </p>
                    </div>
                    <span
                      className="text-xs text-muted-foreground shrink-0"
                      title={format(createdAt, 'PPpp')}
                    >
                      {formatDistanceToNow(createdAt, { addSuffix: true })}
                    </span>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default NotificationsHistoryPage;
