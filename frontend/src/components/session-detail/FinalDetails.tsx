// FinalDetails of the session detail page (F5-04). Renders the state of useSessionDetail.
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card';
import { Calendar as CalendarIcon, Dice6, CheckCircle2 } from 'lucide-react';
import { format } from 'date-fns';
import type { SessionDetail } from './useSessionDetail';

export const FinalDetails = ({ games, session }: Pick<SessionDetail, 'games' | 'session'>) => (
  session.status === 'closed' && (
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
              <CalendarIcon className="h-5 w-5 text-primary" />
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
  )
);
