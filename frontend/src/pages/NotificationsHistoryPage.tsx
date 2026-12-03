import { t } from 'i18next';
import { useTranslation } from 'react-i18next';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { formatDistanceToNow } from 'date-fns';
import { Bell } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent } from '../components/ui/card';
import { Badge } from '../components/ui/badge';
import { Button } from '../components/ui/button';
import { toast } from 'sonner';
import { queryKeys } from '../lib/queryClient';
import {
  inviteAnswerLabel,
  inviteResponseErrorMessage,
  isPendingGroupInvite,
  notificationTargetPath,
} from '../lib/notifications';
import type { AppNotification } from '../lib/types';
import { formatDate } from '@/i18n/dates';

// the label of a type of notification; an unknown type shows as it came
const typeLabel = (type: string): string => {
  switch (type) {
    case 'session_invite': return t('notifications.types.session_invite');
    case 'session_cancelled': return t('notifications.types.session_cancelled');
    case 'session_tie_break': return t('notifications.types.session_tie_break');
    case 'session_closed': return t('notifications.types.session_closed');
    case 'group_invite': return t('notifications.types.group_invite');
    case 'group_invite_response': return t('notifications.types.group_invite_response');
    default: return type;
  }
};

const targetPath = notificationTargetPath;

// what the history page reads of a notification, besides the shared fields
type HistoryNotification = AppNotification & { created_at: string; notification_type: string };

export const NotificationsHistoryPage = () => {
  useTranslation(); // draws again when the language changes
  useTranslation(); // draws again when the language changes
  const { api } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // always reloaded when the page opens: it is the full history
  const { data: notifications = [], isLoading: loading } = useQuery<HistoryNotification[]>({
    queryKey: queryKeys.notificationsHistory,
    queryFn: async () => (await api().get('/notifications?limit=200')).data,
    staleTime: 0,
  });
  const fetchNotifications = () => queryClient.invalidateQueries({ queryKey: queryKeys.notifications });

  const respondToInvite = async (notif: HistoryNotification, accepted: boolean) => {
    try {
      await api().post(`/playgroups/${notif.data?.group_id}/invite-response`, {
        notification_id: notif.id,
        accepted,
      });
      toast.success(accepted ? t('notifications.invitationAccepted') : t('notifications.invitationDeclined'));
    } catch (error) {
      toast.error(inviteResponseErrorMessage(error));
    }
    // Reload either way: after a 409 the invite shows as answered.
    await fetchNotifications();
  };

  const openNotif = async (notif: HistoryNotification) => {
    const path = targetPath(notif);
    if (!path) return;
    if (!notif.read) {
      try {
        await api().patch(`/notifications/${notif.id}/read`);
        const markRead = (list: HistoryNotification[] = []) => list.map(n => (n.id === notif.id ? { ...n, read: true } : n));
        queryClient.setQueryData(queryKeys.notificationsHistory, markRead);
        queryClient.setQueryData(queryKeys.notificationsDropdown, markRead);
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
        <h1 className="text-3xl font-bold text-foreground">{t('notifications.title')}</h1>
        <p className="text-muted-foreground mt-1">{t('notifications.historyHint')}</p>
      </div>

      {notifications.length === 0 ? (
        <Card className="bg-card border-border">
          <CardContent className="flex flex-col items-center justify-center py-16">
            <Bell className="h-16 w-16 text-muted-foreground mb-4" />
            <h3 className="text-xl font-semibold text-foreground mb-2">{t('notifications.historyNone')}</h3>
            <p className="text-muted-foreground text-center max-w-md">
              {t('notifications.historyNoneHint')}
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
                  notif.read && !isPendingGroupInvite(notif) ? 'opacity-70' : '',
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
                          {typeLabel(notif.notification_type)}
                        </Badge>
                        {inviteAnswerLabel(notif) && (
                          <Badge className="text-xs" data-testid={`invite-answer-${notif.id}`}>
                            {inviteAnswerLabel(notif)}
                          </Badge>
                        )}
                        <p className={`font-medium ${notif.read ? 'text-muted-foreground' : 'text-foreground'}`}>
                          {notif.title}
                        </p>
                      </div>
                      <p className="text-sm text-muted-foreground mt-1 break-words">
                        {notif.message}
                      </p>
                      {isPendingGroupInvite(notif) && (
                        <div className="flex gap-2 mt-3 max-w-xs" onClick={(e) => e.stopPropagation()}>
                          <Button
                            size="sm"
                            className="flex-1 h-8"
                            onClick={() => respondToInvite(notif, true)}
                            data-testid={`accept-invite-${notif.id}`}
                          >
                            {t('notifications.accept')}
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            className="flex-1 h-8"
                            onClick={() => respondToInvite(notif, false)}
                            data-testid={`decline-invite-${notif.id}`}
                          >
                            {t('notifications.decline')}
                          </Button>
                        </div>
                      )}
                    </div>
                    <span
                      className="text-xs text-muted-foreground shrink-0"
                      title={formatDate(createdAt, 'PPpp')}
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
