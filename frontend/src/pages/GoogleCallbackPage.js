import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { toast } from 'sonner';
import { Loader2, XCircle } from 'lucide-react';
import { Button } from '../components/ui/button';

export const GoogleCallbackPage = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { loginWithToken } = useAuth();
  const [error, setError] = useState(null);

  useEffect(() => {
    const token = searchParams.get('token');
    const errorParam = searchParams.get('error');

    if (errorParam === 'google_denied') {
      setError('Google sign-in was cancelled.');
      setTimeout(() => navigate('/auth', { replace: true }), 3000);
      return;
    }

    if (!token) {
      setError('Invalid Google callback. Please try again.');
      setTimeout(() => navigate('/auth', { replace: true }), 3000);
      return;
    }

    loginWithToken(token)
      .then(() => {
        toast.success('Signed in with Google!');
        navigate('/dashboard', { replace: true });
      })
      .catch(() => {
        setError('Google sign-in failed. Please try again.');
        setTimeout(() => navigate('/auth', { replace: true }), 3000);
      });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-6">
        <div className="flex flex-col items-center gap-4 text-center max-w-sm">
          <XCircle className="h-12 w-12 text-destructive" />
          <p className="text-foreground font-medium">{error}</p>
          <p className="text-sm text-muted-foreground">Redirecting to login...</p>
          <Button variant="outline" className="rounded-full" onClick={() => navigate('/auth', { replace: true })}>
            Back to login
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background flex items-center justify-center">
      <div className="flex flex-col items-center gap-4">
        <Loader2 className="h-10 w-10 animate-spin text-primary" />
        <p className="text-muted-foreground">Signing in with Google...</p>
      </div>
    </div>
  );
};

export default GoogleCallbackPage;
