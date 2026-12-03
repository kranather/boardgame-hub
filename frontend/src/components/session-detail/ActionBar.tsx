// ActionBar of the session detail page (F5-04). Renders the state of useSessionDetail.
import { t } from 'i18next';
import { Button } from '../ui/button';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from '../ui/alert-dialog';
import { LogOut } from 'lucide-react';
import type { SessionDetail } from './useSessionDetail';

export const ActionBar = ({ canSubmit, canVote, canWithdraw, handleSubmitVotes, handleWithdraw, voting }: Pick<SessionDetail, 'canSubmit' | 'canVote' | 'canWithdraw' | 'handleSubmitVotes' | 'handleWithdraw' | 'voting'>) => (
  (canVote || canWithdraw) && (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-4 border-t border-border">
      {canWithdraw && (
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button variant="outline" className="rounded-full gap-2 text-destructive border-destructive hover:bg-destructive/10">
              <LogOut className="h-4 w-4" /> {t('session.withdraw')}
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>{t('session.withdrawTitle')}</AlertDialogTitle>
              <AlertDialogDescription>
                {t('session.withdrawConfirm')}
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>{t('session.stay')}</AlertDialogCancel>
              <AlertDialogAction onClick={handleWithdraw} className="bg-destructive hover:bg-destructive/90">
                {t('session.withdraw')}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      )}
      {canVote && (
        <Button
          onClick={handleSubmitVotes}
          disabled={!canSubmit || voting}
          className="rounded-full px-8 sm:ml-auto"
          data-testid="submit-votes-btn"
        >
          {voting ? t('session.submitting') : t('session.submitVotes')}
        </Button>
      )}
    </div>
  )
);
