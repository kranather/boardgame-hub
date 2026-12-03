import { t } from 'i18next';
import { useTranslation } from 'react-i18next';
import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { toast } from 'sonner';
import { Loader2, XCircle } from 'lucide-react';
import { Button } from '../components/ui/button';

export const GoogleCallbackPage = () => {
  useTranslation(); // draws again when the language changes
  useTranslation(); // draws again when the language changes
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { loginViaCookie } = useAuth();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const errorParam = searchParams.get('error');

    if (errorParam === 'google_denied') {
      setError(t('googleCallback.cancelled'));
      setTimeout(() => navigate('/auth', { replace: true }), 3000);
      return;
    }

    // The backend has already set an HttpOnly cookie on the redirect; we only
    // need to load the user profile to populate auth state.
    loginViaCookie()
      .then(() => {
        toast.success(t('auth.googleSignedIn'));
        navigate('/dashboard', { replace: true });
      })
      .catch(() => {
        setError(t('googleCallback.failed'));
        setTimeout(() => navigate('/auth', { replace: true }), 3000);
      });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-6">
        <div className="flex flex-col items-center gap-4 text-center max-w-sm">
          <XCircle className="h-12 w-12 text-destructive" />
          <p className="text-foreground font-medium">{error}</p>
          <p className="text-sm text-muted-foreground">{t('googleCallback.redirecting')}</p>
          <Button variant="outline" className="rounded-full" onClick={() => navigate('/auth', { replace: true })}>
            {t('googleCallback.back')}
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background flex items-center justify-center">
      <div className="flex flex-col items-center gap-4">
        <Loader2 className="h-10 w-10 animate-spin text-primary" />
        <p className="text-muted-foreground">{t('googleCallback.signingIn')}</p>
      </div>
    </div>
  );
};

export default GoogleCallbackPage;
