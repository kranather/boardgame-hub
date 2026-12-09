import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from './ui/alert-dialog';
import { useAuth } from '../contexts/AuthContext';
import { errorMessage } from '../lib/api';
import { queryKeys } from '../lib/queryClient';

/**
 * "Clear library" (GH-9): removes every game from the user's library after a
 * yes/no confirmation. The catalogue and the sessions already created stay.
 * The backend refuses (409) while a BGG collection import is running.
 */
export const ClearLibraryCard = () => {
  const { t } = useTranslation();
  const { api } = useAuth();
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);

  const handleClear = async () => {
    setBusy(true);
    try {
      const { data } = await api().delete('/library/');
      toast.success(t('settings.clearLibrary.done', { count: data.deleted }));
      await queryClient.invalidateQueries({ queryKey: queryKeys.library() });
      await queryClient.invalidateQueries({ queryKey: ['available-games'] });
    } catch (error) {
      const status = (error as { response?: { status?: number } })?.response?.status;
      toast.error(status === 409
        ? t('settings.clearLibrary.importRunning')
        : errorMessage(error, t('settings.clearLibrary.failed')));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="bg-card border-border" data-testid="clear-library-card">
      <CardHeader>
        <CardTitle className="text-xl">{t('settings.clearLibrary.title')}</CardTitle>
        <CardDescription>
          {t('settings.clearLibrary.description')}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button variant="destructive" disabled={busy} data-testid="clear-library-btn">
              {busy ? t('settings.clearLibrary.busy') : t('settings.clearLibrary.button')}
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>{t('settings.clearLibrary.confirmTitle')}</AlertDialogTitle>
              <AlertDialogDescription>
                {t('settings.clearLibrary.confirmDescription')}
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>{t('common.no')}</AlertDialogCancel>
              <AlertDialogAction
                onClick={handleClear}
                className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              >
                {t('common.yes')}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </CardContent>
    </Card>
  );
};
