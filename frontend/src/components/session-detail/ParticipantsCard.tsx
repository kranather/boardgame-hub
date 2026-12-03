// ParticipantsCard of the session detail page (F5-04). Renders the state of useSessionDetail.
import { t } from 'i18next';
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card';
import { Users, CheckCircle2, XCircle, Clock } from 'lucide-react';
import type { SessionDetail } from './useSessionDetail';

const StatusIcon = ({ status }: { status: string }) => {
  switch (status) {
    case 'accepted':
      return <CheckCircle2 className="h-5 w-5 text-green-500" />;
    case 'declined':
      return <XCircle className="h-5 w-5 text-red-500" />;
    default:
      return <Clock className="h-5 w-5 text-yellow-500" />;
  }
};

export const ParticipantsCard = ({ participants, session }: Pick<SessionDetail, 'participants' | 'session'>) => (
  <div className="min-w-0">
    <Card className="bg-card border-border">
      <CardHeader>
        <CardTitle className="text-lg flex items-center gap-2">
          <Users className="h-5 w-5" /> {t('session.participants', { count: participants.length })}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-2">
          {participants.map((participant) => (
            <div
              key={participant.user_id}
              className="flex items-center justify-between p-3 rounded-lg bg-secondary/50"
            >
              <div className="flex items-center gap-3 min-w-0 overflow-hidden">
                <div className="h-8 w-8 rounded-full bg-primary/20 flex items-center justify-center">
                  <span className="text-xs font-medium text-primary">
                    {(participant.display_name || participant.nickname || '?')[0].toUpperCase()}
                  </span>
                </div>
                <div>
                  <p className="text-sm font-medium text-foreground truncate">
                    {participant.display_name || participant.nickname}
                  </p>
                  {participant.user_id === session.created_by && (
                    <p className="text-xs text-muted-foreground">{t('session.creator')}</p>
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
);
