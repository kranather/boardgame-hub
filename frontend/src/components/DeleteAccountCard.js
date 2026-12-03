import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { useAuth } from '../contexts/AuthContext';
import { errorMessage } from '../lib/api';

/**
 * "Delete my account" (F6-06). The user confirms by typing their nickname; what
 * happens to groups and sessions is told before, not after.
 */
export const DeleteAccountCard = () => {
  const { user, deleteAccount } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState('');
  const [deleteCalendar, setDeleteCalendar] = useState(false);
  const [busy, setBusy] = useState(false);

  const hasCalendar = !!user?.google_calendar_id;
  const matches = typed.trim() === user?.nickname;

  const close = () => {
    setOpen(false);
    setTyped('');
    setDeleteCalendar(false);
  };

  const handleDelete = async () => {
    setBusy(true);
    try {
      await deleteAccount(typed.trim(), hasCalendar && deleteCalendar);
      toast.success('Your account has been deleted');
      navigate('/');
    } catch (error) {
      toast.error(errorMessage(error, 'Could not delete the account. Try again later.'));
      setBusy(false);
    }
  };

  return (
    <Card className="bg-card border-destructive/40" data-testid="delete-account-card">
      <CardHeader>
        <CardTitle className="text-xl text-destructive">Delete account</CardTitle>
        <CardDescription>
          Permanently delete your account and all your data. This cannot be undone.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!open ? (
          <Button
            variant="destructive"
            onClick={() => setOpen(true)}
            data-testid="delete-account-open-btn"
          >
            Delete my account
          </Button>
        ) : (
          <div className="space-y-4" data-testid="delete-account-confirm">
            <ul className="list-disc pl-5 text-sm text-muted-foreground space-y-1">
              <li>
                Your profile, library, notifications and Google connection are deleted. Your votes
                and your place in every session are removed.
              </li>
              <li>
                Groups where you are the only member are deleted with their sessions. In the others,
                if you are the only admin, the member who has been there longest becomes admin.
              </li>
              <li>
                Sessions you created that are still open are cancelled and the participants are told.
                Closed ones stay in the group history, without you.
              </li>
            </ul>
            {hasCalendar && (
              <label className="flex items-start gap-2 text-sm">
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={deleteCalendar}
                  onChange={(e) => setDeleteCalendar(e.target.checked)}
                  data-testid="delete-account-calendar"
                />
                <span>Also delete the BoardGameHub calendar from my Google Calendar</span>
              </label>
            )}
            <div className="space-y-2">
              <Label htmlFor="delete-account-nickname">
                Type your nickname <span className="font-semibold">{user?.nickname}</span> to confirm
              </Label>
              <Input
                id="delete-account-nickname"
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                autoComplete="off"
                data-testid="delete-account-nickname"
              />
            </div>
            <div className="flex gap-2">
              <Button variant="outline" onClick={close} disabled={busy}>
                Cancel
              </Button>
              <Button
                variant="destructive"
                onClick={handleDelete}
                disabled={!matches || busy}
                data-testid="delete-account-confirm-btn"
              >
                {busy ? 'Deleting...' : 'Delete everything'}
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
};
