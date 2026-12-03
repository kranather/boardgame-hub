import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { toast } from 'sonner';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { useAuth } from '../contexts/AuthContext';
import { errorMessage } from '../lib/api';

// The backend allows one email per minute for each address (F1-12): the button
// waits as long, so the user is not left clicking on something that does nothing.
export const RESEND_WAIT_SECONDS = 60;

/**
 * "Resend the verification email". With `email` it asks nothing; without it
 * (someone who logged in with a nickname) it asks for the address.
 */
export const ResendVerification = ({ email = '' }) => {
  const { t } = useTranslation();
  const { resendVerification } = useAuth();
  const [typed, setTyped] = useState('');
  const [sending, setSending] = useState(false);
  const [wait, setWait] = useState(0);
  const address = (email || typed).trim();

  useEffect(() => {
    if (wait <= 0) return undefined;
    const timer = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  const handleResend = async () => {
    setSending(true);
    try {
      // Always the same message, whether the account exists or not
      const message = await resendVerification(address);
      toast.success(message);
      setWait(RESEND_WAIT_SECONDS);
    } catch (error) {
      // 429: the backend says how long to wait (rate limit, F4-11)
      toast.error(errorMessage(error, t('auth.resendFailed')));
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-2" data-testid="resend-verification">
      {!email && (
        <Input
          type="email"
          placeholder={t('auth.yourEmail')}
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          autoComplete="email"
          data-testid="resend-email-input"
        />
      )}
      <Button
        type="button"
        variant="outline"
        className="w-full rounded-full"
        onClick={handleResend}
        disabled={sending || wait > 0 || !address}
        data-testid="resend-verification-btn"
      >
        {wait > 0 ? t('auth.resendWait', { seconds: wait }) : sending ? t('auth.sending') : t('auth.resend')}
      </Button>
    </div>
  );
};
