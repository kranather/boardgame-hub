// ResponseBanner of the session detail page (F5-04). Renders the state of useSessionDetail.
import { t } from 'i18next';
import { Card, CardContent } from '../ui/card';
import { Button } from '../ui/button';
import { Check, X } from 'lucide-react';
import type { SessionDetail } from './useSessionDetail';

export const ResponseBanner = ({ currentParticipant, handleRespond, session }: Pick<SessionDetail, 'currentParticipant' | 'handleRespond' | 'session'>) => (
  currentParticipant?.status === 'pending' && session.status !== 'cancelled' && (
    <Card className="bg-primary/10 border-primary/30">
      <CardContent className="flex flex-col sm:flex-row items-center justify-between py-4 gap-4">
        <p className="text-foreground font-medium">{t('session.invited')}</p>
        <div className="flex gap-3">
          <Button
            variant="outline"
            className="rounded-full gap-2"
            onClick={() => handleRespond('declined')}
            data-testid="decline-btn"
          >
            <X className="h-4 w-4" /> {t('notifications.decline')}
          </Button>
          <Button
            className="rounded-full bg-primary hover:bg-primary/90 gap-2"
            onClick={() => handleRespond('accepted')}
            data-testid="accept-btn"
          >
            <Check className="h-4 w-4" /> {t('notifications.accept')}
          </Button>
        </div>
      </CardContent>
    </Card>
  )
);
