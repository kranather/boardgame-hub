import { useState, type FormEvent } from 'react';
import type { HttpError } from '../lib/types';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { toast } from 'sonner';
import { Trans, useTranslation } from 'react-i18next';
import { Dice6, Mail, Lock, User, AtSign, CalendarDays } from 'lucide-react';
import { AppFooter } from '../components/AppFooter';
import { PRIVACY_POLICY_URL } from '../lib/legal';
import { isNativeApp, signInWithGoogleNative } from '../helpers/googleAuth';
import { ResendVerification } from '../components/ResendVerification';
import { errorMessage } from '../lib/api';

const GOOGLE_LOGIN_URL = `${import.meta.env.REACT_APP_BACKEND_URL}/api/auth/google/login`;
const ENABLE_REGISTRATION = import.meta.env.REACT_APP_ENABLE_REGISTRATION === 'true';

// Google "G" logo — official brand colors
const GoogleIcon = () => (
  <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
    <path fill="#4285F4" d="M17.64 9.2c0-.637-.057-1.251-.164-1.84H9v3.481h4.844c-.209 1.125-.843 2.078-1.796 2.716v2.259h2.908c1.702-1.567 2.684-3.875 2.684-6.615z"/>
    <path fill="#34A853" d="M9 18c2.43 0 4.467-.806 5.956-2.184l-2.908-2.259c-.806.54-1.837.86-3.048.86-2.344 0-4.328-1.584-5.036-3.711H.957v2.332A8.997 8.997 0 0 0 9 18z"/>
    <path fill="#FBBC05" d="M3.964 10.706A5.41 5.41 0 0 1 3.682 9c0-.593.102-1.17.282-1.706V4.962H.957A8.996 8.996 0 0 0 0 9c0 1.452.348 2.827.957 4.038l3.007-2.332z"/>
    <path fill="#EA4335" d="M9 3.58c1.321 0 2.508.454 3.44 1.345l2.582-2.58C13.463.891 11.426 0 9 0A8.997 8.997 0 0 0 .957 4.962L3.964 7.294C4.672 5.163 6.656 3.58 9 3.58z"/>
  </svg>
);

const GoogleDivider = () => {
  const { t } = useTranslation();
  return (
  <div className="relative my-5">
    <div className="absolute inset-0 flex items-center">
      <span className="w-full border-t border-border" />
    </div>
    <div className="relative flex justify-center text-xs uppercase">
      <span className="bg-card px-2 text-muted-foreground">{t('auth.or')}</span>
    </div>
  </div>
  );
};

const GoogleButton = ({ label }: { label: string }) => {
  const { t } = useTranslation();
  const native = isNativeApp();
  const { loginViaGoogleMobile } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);

  const handleClick = async () => {
    if (!native) {
      window.location.href = GOOGLE_LOGIN_URL;
      return;
    }
    if (busy) return;
    setBusy(true);
    try {
      const credentials = await signInWithGoogleNative();
      await loginViaGoogleMobile(credentials);
      toast.success(t('auth.googleSignedIn'));
      navigate('/dashboard');
    } catch (error) {
      const message = errorMessage(error, (error as Error)?.message || t('auth.googleFailed'));
      toast.error(message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-3">
      <Button
        type="button"
        variant="outline"
        className="w-full rounded-full gap-2"
        onClick={handleClick}
        disabled={busy}
      >
        <GoogleIcon /> {busy ? t('auth.signingIn') : label}
      </Button>
      {/* Scope consent info — same calendar.app.created scope on web and mobile */}
      <div className="rounded-lg bg-secondary/40 p-3 space-y-1.5">
        <p className="text-xs font-medium text-foreground flex items-center gap-1.5">
          <CalendarDays className="h-3.5 w-3.5 text-primary" /> {t('auth.calendarPermissionTitle')}
        </p>
        <p className="text-xs text-muted-foreground leading-relaxed">
          {t('auth.calendarPermissionIntro')}
        </p>
        <ul className="text-xs text-muted-foreground space-y-1 pl-3">
          <li className="flex items-start gap-1.5">
            <span className="text-primary mt-0.5">●</span>
            <span><span className="text-foreground font-medium">{t('auth.calendarDedicated')}</span> — {t('auth.calendarDedicatedText')}</span>
          </li>
        </ul>
      </div>
    </div>
  );
};

export const AuthPage = () => {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const defaultTab = searchParams.get('mode') === 'register' ? 'register' : 'login';
  const [activeTab, setActiveTab] = useState(defaultTab);
  
  return (
    <div className="min-h-screen bg-background relative overflow-hidden flex flex-col">
      <div className="flex flex-1">
      {/* Left side - Image */}
      <div className="hidden lg:flex lg:w-1/2 relative">
        <div className="absolute inset-0">
          <img 
            src="https://images.unsplash.com/photo-1698226929469-89f978943470?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzNzl8MHwxfHNlYXJjaHwyfHxib2FyZCUyMGdhbWUlMjBjb2xsZWN0aW9uJTIwc2hlbGYlMjBtb2Rlcm58ZW58MHx8fHwxNzY5MzQxMDEyfDA&ixlib=rb-4.1.0&q=85"
            alt={t('auth.heroAlt')}
            className="w-full h-full object-cover"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-background/80 to-background/20" />
        </div>
        <div className="relative z-10 p-12 flex flex-col justify-end">
          <div className="flex items-center gap-3 mb-6">
            <Dice6 className="h-10 w-10 text-primary" />
            <span className="text-2xl font-bold text-foreground">BoardGame Hub</span>
          </div>
          <h1 className="text-4xl font-bold text-foreground mb-4">
            <Trans i18nKey="auth.heroTitle" components={{ br: <br /> }} />
          </h1>
          <p className="text-lg text-muted-foreground max-w-md">
            {t('auth.heroText')}
          </p>
        </div>
      </div>

      {/* Right side - Auth forms */}
      <div className="flex-1 flex items-center justify-center p-6 lg:p-12">
        <div className="w-full max-w-md">
          {/* Mobile logo */}
          <div className="flex items-center justify-center gap-3 mb-8 lg:hidden">
            <Dice6 className="h-10 w-10 text-primary" />
            <span className="text-2xl font-bold text-foreground">BoardGame Hub</span>
          </div>

          <Card className="bg-card border-border">
            <CardHeader className="space-y-1">
              <CardTitle className="text-2xl font-bold text-center">
                {activeTab === 'login' ? t('auth.welcomeBack') : t('auth.createAccount')}
              </CardTitle>
              <CardDescription className="text-center">
                {activeTab === 'login' 
                  ? t('auth.signInSubtitle')
                  : t('auth.signUpSubtitle')}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Tabs value={activeTab} onValueChange={setActiveTab}>
                <TabsList className="grid w-full grid-cols-2 mb-6">
                  <TabsTrigger value="login" data-testid="login-tab">{t('auth.login')}</TabsTrigger>
                  <TabsTrigger value="register" data-testid="register-tab">{t('auth.register')}</TabsTrigger>
                </TabsList>
                <TabsContent value="login">
                  <LoginForm />
                </TabsContent>
                <TabsContent value="register">
                  {ENABLE_REGISTRATION ? <RegisterForm /> : <RegistrationClosed />}
                </TabsContent>
              </Tabs>
              <p className="mt-6 text-center text-xs text-muted-foreground" data-testid="auth-privacy-notice">
                <Trans i18nKey="auth.privacyNotice" components={{ policy: <a href={PRIVACY_POLICY_URL} className="underline hover:text-foreground" /> }} />
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
      </div>{/* end two-column flex */}
      <AppFooter />
    </div>
  );
};

const RegistrationClosed = () => {
  const { t } = useTranslation();
  return (
  <div className="text-center space-y-4 py-6">
    <div className="flex justify-center">
      <Dice6 className="h-12 w-12 text-primary opacity-60" />
    </div>
    <h3 className="text-lg font-semibold text-foreground">{t('auth.betaTitle')}</h3>
    <p className="text-sm text-muted-foreground leading-relaxed">
      {t('auth.betaText')}
    </p>
    <p className="text-sm text-muted-foreground leading-relaxed">
      {t('auth.betaContact')}
    </p>
    <a
      href="mailto:kantotaster@gmail.com"
      className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-primary/10 border border-primary/30 text-primary text-sm font-medium hover:bg-primary/20 transition-colors"
    >
      <Mail className="h-4 w-4" />
      kantotaster@gmail.com
    </a>
  </div>
  );
};

const LoginForm = () => {
  const { t } = useTranslation();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  // 403 on login: the password is right but the email is not verified yet
  const [notVerified, setNotVerified] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setNotVerified(false);
    try {
      await login(identifier, password);
      toast.success(t('auth.welcomeBackToast'));
      navigate('/dashboard');
    } catch (error) {
      setNotVerified((error as HttpError).response?.status === 403);
      toast.error(errorMessage(error, t('auth.loginFailed')));
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="identifier">{t('auth.identifier')}</Label>
        <div className="relative">
          <User className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            id="identifier"
            type="text"
            placeholder={t('auth.identifierPlaceholder')}
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
            className="pl-10"
            required
            autoComplete="username"
            data-testid="login-email-input"
          />
        </div>
      </div>
      <div className="space-y-2">
        <Label htmlFor="password">{t('auth.password')}</Label>
        <div className="relative">
          <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            id="password"
            type="password"
            placeholder="••••••••"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="pl-10"
            required
            data-testid="login-password-input"
          />
        </div>
      </div>
      <Button
        type="submit"
        className="w-full rounded-full bg-primary hover:bg-primary/90 btn-hover"
        disabled={loading}
        data-testid="login-submit-btn"
      >
        {loading ? t('auth.signingIn') : t('auth.signIn')}
      </Button>
      {notVerified && (
        <ResendVerification email={identifier.includes('@') ? identifier.trim() : ''} />
      )}
      <GoogleDivider />
      <GoogleButton label={t('auth.continueGoogle')} />
    </form>
  );
};

const RegisterForm = () => {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [nickname, setNickname] = useState('');
  // const [displayName, setDisplayName] = useState('');
  const [loading, setLoading] = useState(false);
  const [registered, setRegistered] = useState(false);
  const { register } = useAuth();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await register(email, password, nickname);
      toast.success(t('auth.accountCreated'));
      //navigate('/dashboard');
      setRegistered(true);
    } catch (error) {
      toast.error(errorMessage(error, t('auth.registrationFailed')));
    } finally {
      setLoading(false);
    }
  };

  
  if (registered) {
    return (
      <div className="text-center space-y-4 py-4">
        <div className="flex justify-center">
          <Mail className="h-12 w-12 text-primary" />
        </div>
        <h3 className="text-lg font-semibold">{t('auth.checkEmail')}</h3>
        <p className="text-sm text-muted-foreground">
          <Trans i18nKey="auth.verificationSent" values={{ email }} components={{ strong: <span className="font-medium text-foreground" /> }} />
        </p>
        <p className="text-xs text-muted-foreground">
          {t('auth.notReceived')}
        </p>
        <ResendVerification email={email} />
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="reg-email">{t('auth.email')}</Label>
        <div className="relative">
          <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            id="reg-email"
            type="email"
            placeholder="name@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="pl-10"
            required
            data-testid="register-email-input"
          />
        </div>
      </div>
      <div className="space-y-2">
        <Label htmlFor="nickname">{t('auth.nickname')}</Label>
        <div className="relative">
          <AtSign className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            id="nickname"
            type="text"
            placeholder="gamer123"
            value={nickname}
            onChange={(e) => setNickname(e.target.value)}
            className="pl-10"
            required
            data-testid="register-nickname-input"
          />
        </div>
      </div>
      <div className="space-y-2">
        <Label htmlFor="reg-password">{t('auth.password')}</Label>
        <div className="relative">
          <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            id="reg-password"
            type="password"
            placeholder="••••••••"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="pl-10"
            required
            minLength={6}
            data-testid="register-password-input"
          />
        </div>
      </div>
      <Button
        type="submit"
        className="w-full rounded-full bg-primary hover:bg-primary/90 btn-hover"
        disabled={loading}
        data-testid="register-submit-btn"
      >
        {loading ? t('auth.creatingAccount') : t('auth.createAccount')}
      </Button>
      <GoogleDivider />
      <GoogleButton label={t('auth.signUpGoogle')} />
    </form>
  );
};
