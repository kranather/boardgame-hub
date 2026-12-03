// TieBreakBanner of the session detail page (F5-04). Renders the state of useSessionDetail.
import { Card, CardContent } from '../ui/card';
import { Button } from '../ui/button';
import { AlertTriangle, Gavel } from 'lucide-react';
import type { SessionDetail } from './useSessionDetail';

export const TieBreakBanner = ({ hasTieOnDate, hasTieOnGame, isAdmin, openForceClose, session }: Pick<SessionDetail, 'hasTieOnDate' | 'hasTieOnGame' | 'isAdmin' | 'openForceClose' | 'session'>) => (
  session.status === 'tie_break' && (
    <Card className="bg-orange-500/10 border-orange-500/30">
      <CardContent className="flex flex-col sm:flex-row items-start sm:items-center justify-between py-4 gap-4">
        <div className="flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 text-orange-400 mt-0.5 shrink-0" />
          <div>
            <p className="font-medium text-foreground">Votes are tied</p>
            <p className="text-sm text-muted-foreground">
              {hasTieOnDate && hasTieOnGame
                ? 'Both the date and the game are tied.'
                : hasTieOnDate
                  ? 'The date vote is tied.'
                  : hasTieOnGame
                    ? 'The game vote is tied.'
                    : 'No clear winner was reached.'}
              {' '}An admin needs to pick the final choice.
            </p>
          </div>
        </div>
        {isAdmin && (
          <Button
            className="rounded-full gap-2 shrink-0"
            onClick={openForceClose}
            data-testid="tie-break-finalize-btn"
          >
            <Gavel className="h-4 w-4" /> Finalize
          </Button>
        )}
      </CardContent>
    </Card>
  )
);
