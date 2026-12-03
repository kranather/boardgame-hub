// FinalDetails of the session detail page (F5-04). Renders the state of useSessionDetail.
import { t } from 'i18next';
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card';
import { Calendar as CalendarIcon, Dice6, CheckCircle2 } from 'lucide-react';
import type { SessionDetail } from './useSessionDetail';
import { formatDate } from '@/i18n/dates';

export const FinalDetails = ({ games, session }: Pick<SessionDetail, 'games' | 'session'>) => (
  session.status === 'closed' && (
    <Card className="bg-card border-border border-green-500/30">
      <CardHeader>
        <CardTitle className="text-xl flex items-center gap-2 text-green-400">
          <CheckCircle2 className="h-5 w-5" /> {t('session.finalized')}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {session.final_date && (
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center">
              <CalendarIcon className="h-5 w-5 text-primary" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">{t('session.date')}</p>
              <p className="font-medium text-foreground">
                {formatDate(new Date(session.final_date), 'full')}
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
              <p className="text-sm text-muted-foreground">{t('session.game')}</p>
              <p className="font-medium text-foreground">
                {games[session.final_boardgame_id].canonical_name}
              </p>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
);
