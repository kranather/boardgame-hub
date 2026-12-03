// Header of the session detail page (F5-04). Renders the state of useSessionDetail.
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from '../ui/alert-dialog';
import { ArrowLeft, Ban, Gavel } from 'lucide-react';
import { format } from 'date-fns';
import { statusClass } from '../../lib/sessionStatus';
import type { SessionDetail } from './useSessionDetail';

export const Header = ({ canCancel, canForceClose, group, handleCancel, navigate, openForceClose, session }: Pick<SessionDetail, 'canCancel' | 'canForceClose' | 'group' | 'handleCancel' | 'openForceClose' | 'session'> & { navigate: (path: string) => void }) => (
  <div className="flex items-start justify-between gap-3">
    <div className="flex items-center gap-4 min-w-0">
      <Button
        variant="ghost"
        size="icon"
        onClick={() => navigate('/sessions')}
        className="rounded-full shrink-0"
      >
        <ArrowLeft className="h-5 w-5" />
      </Button>
      <div className="min-w-0">
        <h1 className="text-3xl font-bold text-foreground truncate">{group?.name}</h1>
        <p className="text-muted-foreground mt-1">
          Created {format(new Date(session.created_at), 'MMMM d, yyyy')}
        </p>
      </div>
    </div>
    <div className="flex flex-col items-end gap-2 shrink-0">
      <Badge variant="outline" className={`${statusClass(session.status)} border`}>
        {session.status}
      </Badge>
      {canForceClose && (
        <Button
          variant="outline"
          className="rounded-full gap-2"
          onClick={openForceClose}
          data-testid="force-close-btn"
        >
          <Gavel className="h-4 w-4" /> Finalize
        </Button>
      )}
      {canCancel && (
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button variant="outline" className="rounded-full gap-2 text-destructive border-destructive hover:bg-destructive/10">
              <Ban className="h-4 w-4" /> Cancel Session
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Cancel Session</AlertDialogTitle>
              <AlertDialogDescription>
                {session.status === 'closed'
                  ? 'This session is already finalized. Cancelling it will remove the event from participants\' calendars and notify everyone.'
                  : 'Are you sure you want to cancel this session? All participants will be notified.'}
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Keep Session</AlertDialogCancel>
              <AlertDialogAction onClick={handleCancel} className="bg-destructive hover:bg-destructive/90">
                Cancel Session
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      )}
    </div>
  </div>
);
