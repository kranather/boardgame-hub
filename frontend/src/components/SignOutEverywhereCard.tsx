import { useState } from 'react';
import { useTranslation } from 'react-i18next';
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
  const { t } = useTranslation();
  const { logoutAll } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);

  const handleClick = async () => {
    setBusy(true);
    try {
      await logoutAll();
      toast.success(t('settings.signOutAll.done'));
      navigate('/auth');
    } catch (error) {
      toast.error(errorMessage(error, t('settings.signOutAll.failed')));
      setBusy(false);
    }
  };

  return (
    <Card className="bg-card border-border" data-testid="sign-out-everywhere-card">
      <CardHeader>
        <CardTitle className="text-xl">{t('settings.signOutAll.title')}</CardTitle>
        <CardDescription>
          {t('settings.signOutAll.description')}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <Button
          variant="outline"
          onClick={handleClick}
          disabled={busy}
          data-testid="sign-out-everywhere-btn"
        >
          {busy ? t('settings.signOutAll.busy') : t('settings.signOutAll.button')}
        </Button>
      </CardContent>
    </Card>
  );
};
