import { useState } from 'react';
import { Trans, useTranslation } from 'react-i18next';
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
  const { t } = useTranslation();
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
      toast.success(t('settings.deleteAccount.done'));
      navigate('/');
    } catch (error) {
      toast.error(errorMessage(error, t('settings.deleteAccount.failed')));
      setBusy(false);
    }
  };

  return (
    <Card className="bg-card border-destructive/40" data-testid="delete-account-card">
      <CardHeader>
        <CardTitle className="text-xl text-destructive">{t('settings.deleteAccount.title')}</CardTitle>
        <CardDescription>
          {t('settings.deleteAccount.description')}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!open ? (
          <Button
            variant="destructive"
            onClick={() => setOpen(true)}
            data-testid="delete-account-open-btn"
          >
            {t('settings.deleteAccount.open')}
          </Button>
        ) : (
          <div className="space-y-4" data-testid="delete-account-confirm">
            <ul className="list-disc pl-5 text-sm text-muted-foreground space-y-1">
              <li>
                {t('settings.deleteAccount.consequenceProfile')}
              </li>
              <li>
                {t('settings.deleteAccount.consequenceGroups')}
              </li>
              <li>
                {t('settings.deleteAccount.consequenceSessions')}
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
                <span>{t('settings.deleteAccount.alsoCalendar')}</span>
              </label>
            )}
            <div className="space-y-2">
              <Label htmlFor="delete-account-nickname">
                <Trans i18nKey="settings.deleteAccount.typeNickname" values={{ nickname: user?.nickname }} components={{ strong: <span className="font-semibold" /> }} />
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
                {t('common.cancel')}
              </Button>
              <Button
                variant="destructive"
                onClick={handleDelete}
                disabled={!matches || busy}
                data-testid="delete-account-confirm-btn"
              >
                {busy ? t('settings.deleteAccount.busy') : t('settings.deleteAccount.confirm')}
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
};
