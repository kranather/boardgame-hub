import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { useAuth } from '../contexts/AuthContext';
import { errorMessage } from '../lib/api';

/**
 * "Sign out of all devices" (F5-10). A login lasts 30 days and renews itself
 * when the app opens: this is how to end it everywhere at once, for example
 * after losing a phone.
 */
export const SignOutEverywhereCard = () => {
  const { logoutAll } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);

  const handleClick = async () => {
    setBusy(true);
    try {
      await logoutAll();
      toast.success('Signed out of all devices');
      navigate('/auth');
    } catch (error) {
      toast.error(errorMessage(error, 'Could not sign out of all devices. Try again later.'));
      setBusy(false);
    }
  };

  return (
    <Card className="bg-card border-border" data-testid="sign-out-everywhere-card">
      <CardHeader>
        <CardTitle className="text-xl">Sessions</CardTitle>
        <CardDescription>
          You stay signed in for 30 days from the last time you opened the app. Signing out of all
          devices ends every session at once, this one included.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <Button
          variant="outline"
          onClick={handleClick}
          disabled={busy}
          data-testid="sign-out-everywhere-btn"
        >
          {busy ? 'Signing out...' : 'Sign out of all devices'}
        </Button>
      </CardContent>
    </Card>
  );
};
