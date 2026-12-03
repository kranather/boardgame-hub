// ActionBar of the session detail page (F5-04). Renders the state of useSessionDetail.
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
              <LogOut className="h-4 w-4" /> Withdraw
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Withdraw from Session</AlertDialogTitle>
              <AlertDialogDescription>
                Are you sure you want to withdraw? Your votes will no longer count.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Stay</AlertDialogCancel>
              <AlertDialogAction onClick={handleWithdraw} className="bg-destructive hover:bg-destructive/90">
                Withdraw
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
          {voting ? 'Submitting...' : 'Submit Votes'}
        </Button>
      )}
    </div>
  )
);
