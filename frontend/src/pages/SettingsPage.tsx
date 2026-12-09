import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Switch } from '../components/ui/switch';
import { Separator } from '../components/ui/separator';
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
} from '../components/ui/alert-dialog';
import { toast } from 'sonner';
import { useTranslation } from 'react-i18next';
import { LANGUAGES } from '@/i18n';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { DeleteAccountCard } from '../components/DeleteAccountCard';
import { ClearLibraryCard } from '../components/ClearLibraryCard';
import { SignOutEverywhereCard } from '../components/SignOutEverywhereCard';
import {
  Bell,
  CalendarDays,
  Copy,
  ExternalLink,
  Palette,
  RefreshCw,
  Save,
  User,
} from 'lucide-react';
import { errorMessage } from '../lib/api';

const PRESET_COLORS = [
  { value: '#8b5cf6', label: 'settings.colors.purple' },
  { value: '#3b82f6', label: 'settings.colors.blue' },
  { value: '#06b6d4', label: 'settings.colors.cyan' },
  { value: '#22c55e', label: 'settings.colors.green' },
  { value: '#f59e0b', label: 'settings.colors.amber' },
  { value: '#f97316', label: 'settings.colors.orange' },
  { value: '#ef4444', label: 'settings.colors.red' },
  { value: '#ec4899', label: 'settings.colors.pink' },
  { value: '#64748b', label: 'settings.colors.slate' },
] as const;

const BACKEND_URL = import.meta.env.REACT_APP_BACKEND_URL;
const GOOGLE_CALENDAR_SCOPE = 'https://www.googleapis.com/auth/calendar.app.created';
const DEFAULT_GOOGLE_CALENDAR_NAME = 'BoardGameHub - Sessions';

export const SettingsPage = () => {
  const { t, i18n } = useTranslation();
  const { user, api, updateUser } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [saving, setSaving] = useState(false);

  const [avatarUrl, setAvatarUrl] = useState(user?.avatar_url || '');
  const [bggUsername, setBggUsername] = useState(user?.bgg_username || '');
  const [emailNotifications, setEmailNotifications] = useState(Boolean(user?.notification_settings?.email_enabled));
  const [themePreference, setThemePreference] = useState(user?.theme_preference || 'dark');
  const [preferredColor, setPreferredColor] = useState(user?.preferred_color || PRESET_COLORS[0].value);

  const [googleCalendarName, setGoogleCalendarName] = useState(
    user?.google_calendar_name || DEFAULT_GOOGLE_CALENDAR_NAME,
  );
  const [googleCalendarEnabled, setGoogleCalendarEnabled] = useState(
    user?.google_calendar_integration_enabled ?? true,
  );
  const [calendarBusy, setCalendarBusy] = useState(false);

  // Toast feedback from the Google re-authorize redirect.
  useEffect(() => {
    const reauth = searchParams.get('google_reauth');
    const err = searchParams.get('google_error');
    if (reauth === 'ok') {
      toast.success(t('settings.calendar.authorized'));
    } else if (err === 'denied') {
      toast.error(t('settings.calendar.denied'));
    }
    if (reauth || err) {
      // Clear the query so the toast doesn't re-fire on re-render.
      searchParams.delete('google_reauth');
      searchParams.delete('google_error');
      setSearchParams(searchParams, { replace: true });
    }
  }, [searchParams, setSearchParams, t]);

  const googleAccount = useMemo(
    () => user?.oauth_accounts?.find((a) => a.provider === 'google'),
    [user],
  );
  const isGoogleUser = !!googleAccount;
  const hasCalendarScope = googleAccount?.granted_scopes?.includes(GOOGLE_CALENDAR_SCOPE) ?? false;

  const feedUrl = user?.calendar_token
    ? `${BACKEND_URL}/api/calendars/feed.ics?token=${user.calendar_token}`
    : null;

  const handleSaveProfile = async () => {
    setSaving(true);
    try {
      const response = await api().patch('/users/me', {
        avatar_url: avatarUrl || null,
        bgg_username: bggUsername || null,
        notification_settings: {
          email_enabled: emailNotifications,
          in_app_enabled: true,
        },
        theme_preference: themePreference,
        preferred_color: preferredColor,
        google_calendar_name: googleCalendarName || DEFAULT_GOOGLE_CALENDAR_NAME,
        google_calendar_integration_enabled: googleCalendarEnabled,
      });
      updateUser(response.data);
      toast.success(t('settings.saved'));
    } catch (error) {
      toast.error(errorMessage(error, t('settings.saveFailed')));
    } finally {
      setSaving(false);
    }
  };

  const ensureCalendarToken = async () => {
    if (user?.calendar_token) return user.calendar_token;
    const response = await api().post('/users/me/calendar-token');
    updateUser(response.data);
    return response.data.calendar_token;
  };

  const handleCopyFeedUrl = async () => {
    try {
      const token = await ensureCalendarToken();
      const url = `${BACKEND_URL}/api/calendars/feed.ics?token=${token}`;
      await navigator.clipboard.writeText(url);
      toast.success(t('settings.feed.copied'));
    } catch (error) {
      toast.error(errorMessage(error, t('settings.feed.copyFailed')));
    }
  };

  const handleOpenInCalendar = async () => {
    try {
      const token = await ensureCalendarToken();
      const httpsUrl = `${BACKEND_URL}/api/calendars/feed.ics?token=${token}`;
      const webcalUrl = httpsUrl.replace(/^https?/, 'webcal');
      window.open(webcalUrl, '_blank', 'noopener');
    } catch (error) {
      toast.error(errorMessage(error, t('settings.feed.openFailed')));
    }
  };

  const handleRegenerateToken = async () => {
    try {
      const response = await api().post('/users/me/calendar-token');
      updateUser(response.data);
      toast.success(t('settings.feed.regenerated'));
    } catch (error) {
      toast.error(errorMessage(error, t('settings.feed.regenerateFailed')));
    }
  };

  const handleDeletePastEvents = async () => {
    setCalendarBusy(true);
    try {
      const response = await api().post('/users/me/google-calendar/delete-past-events');
      const deleted = response.data?.deleted ?? 0;
      toast.success(
        deleted === 0 ? t('settings.calendar.noPastEvents') : t('settings.calendar.deletedPast', { count: deleted }),
      );
    } catch (error) {
      toast.error(errorMessage(error, t('settings.calendar.deletePastFailed')));
    } finally {
      setCalendarBusy(false);
    }
  };

  const handleDeleteCalendar = async () => {
    setCalendarBusy(true);
    try {
      const response = await api().delete('/users/me/google-calendar');
      updateUser(response.data);
      toast.success(t('settings.calendar.deleted'));
    } catch (error) {
      toast.error(errorMessage(error, t('settings.calendar.deleteFailed')));
    } finally {
      setCalendarBusy(false);
    }
  };

  const handleReauthorize = () => {
    window.location.href = `${BACKEND_URL}/api/auth/google/reauthorize`;
  };

  return (
    <div className="max-w-2xl mx-auto space-y-8 animate-fade-in" data-testid="settings-page">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-foreground">{t('nav.settings')}</h1>
        <p className="text-muted-foreground mt-1">
          {t('settings.subtitle')}
        </p>
      </div>

      {/* Profile Section */}
      <Card className="bg-card border-border">
        <CardHeader>
          <CardTitle className="text-xl flex items-center gap-2">
            <User className="h-5 w-5" /> {t('settings.profile.title')}
          </CardTitle>
          <CardDescription>
            {t('settings.profile.description')}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="space-y-2">
            <Label htmlFor="email">{t('auth.email')}</Label>
            <Input
              id="email"
              value={user?.email || ''}
              disabled
              className="bg-secondary/50"
            />
            <p className="text-xs text-muted-foreground">{t('settings.profile.emailLocked')}</p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="nickname">{t('settings.profile.nickname')}</Label>
            <Input
              id="nickname"
              value={user?.nickname || ''}
              disabled
              className="bg-secondary/50"
            />
            <p className="text-xs text-muted-foreground">{t('settings.profile.nicknameLocked')}</p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="avatarUrl">{t('settings.profile.avatarUrl')}</Label>
            <Input
              id="avatarUrl"
              value={avatarUrl}
              onChange={(e) => setAvatarUrl(e.target.value)}
              placeholder="https://example.com/avatar.jpg"
              data-testid="avatar-url-input"
            />
            {avatarUrl && (
              <div className="flex items-center gap-3 mt-2">
                <img
                  src={avatarUrl}
                  alt={t('settings.profile.avatarPreview')}
                  className="h-12 w-12 rounded-full object-cover border border-border"
                  onError={(e) => { e.currentTarget.style.display = 'none'; }}
                />
                <span className="text-sm text-muted-foreground">{t('settings.appearance.preview')}</span>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* BoardGameGeek Integration */}
      <Card className="bg-card border-border">
        <CardHeader>
          <CardTitle className="text-xl flex items-center gap-2">
            <ExternalLink className="h-5 w-5" /> BoardGameGeek
          </CardTitle>
          <CardDescription>
            {t('settings.bgg.description')}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="bggUsername">{t('settings.bgg.username')}</Label>
            <Input
              id="bggUsername"
              value={bggUsername}
              onChange={(e) => setBggUsername(e.target.value)}
              placeholder={t('settings.bgg.usernamePlaceholder')}
              data-testid="bgg-username-input"
            />
            <p className="text-xs text-muted-foreground">
              {t('settings.bgg.usernameHint')}
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Calendar Feed (ICS) */}
      <Card className="bg-card border-border" data-testid="ics-feed-card">
        <CardHeader>
          <CardTitle className="text-xl flex items-center gap-2">
            <CalendarDays className="h-5 w-5" /> {t('settings.feed.title')}
          </CardTitle>
          <CardDescription>
            {t('settings.feed.description')}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col sm:flex-row gap-2">
            <Button
              variant="outline"
              onClick={handleOpenInCalendar}
              className="gap-2"
              data-testid="ics-open-btn"
            >
              <ExternalLink className="h-4 w-4" /> {t('settings.feed.open')}
            </Button>
            <Button
              variant="outline"
              onClick={handleCopyFeedUrl}
              className="gap-2"
              data-testid="ics-copy-btn"
            >
              <Copy className="h-4 w-4" /> {t('settings.feed.copy')}
            </Button>
          </div>

          {feedUrl && (
            <div className="space-y-2">
              <Label htmlFor="feedUrl" className="text-xs">{t('settings.feed.url')}</Label>
              <Input
                id="feedUrl"
                value={feedUrl}
                readOnly
                className="bg-secondary/50 font-mono text-xs"
              />
            </div>
          )}

          <Separator />

          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="font-medium text-foreground text-sm">{t('settings.feed.regenerateTitle')}</p>
              <p className="text-xs text-muted-foreground">
                {t('settings.feed.regenerateHint')}
              </p>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={handleRegenerateToken}
              className="gap-2 shrink-0"
              data-testid="ics-regen-btn"
            >
              <RefreshCw className="h-3.5 w-3.5" /> {t('settings.feed.regenerate')}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Google Calendar push — only for users logged in with Google */}
      {isGoogleUser && (
        <Card className="bg-card border-border" data-testid="google-calendar-card">
          <CardHeader>
            <CardTitle className="text-xl flex items-center gap-2">
              <CalendarDays className="h-5 w-5" /> Google Calendar
            </CardTitle>
            <CardDescription>
              {t('settings.calendar.description')}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            {!hasCalendarScope ? (
              <div className="space-y-3">
                <p className="text-sm text-muted-foreground">
                  {t('settings.calendar.grant')}
                </p>
                <Button
                  onClick={handleReauthorize}
                  className="gap-2"
                  data-testid="google-cal-authorize-btn"
                >
                  <ExternalLink className="h-4 w-4" /> {t('settings.calendar.authorize')}
                </Button>
              </div>
            ) : (
              <>
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium text-foreground">{t('settings.calendar.enable')}</p>
                    <p className="text-sm text-muted-foreground">
                      {t('settings.calendar.enableHint')}
                    </p>
                  </div>
                  <Switch
                    checked={googleCalendarEnabled}
                    onCheckedChange={setGoogleCalendarEnabled}
                    data-testid="google-cal-enabled-toggle"
                  />
                </div>

                <Separator />

                <div className="space-y-2">
                  <Label htmlFor="gcal-name">{t('settings.calendar.name')}</Label>
                  <Input
                    id="gcal-name"
                    value={googleCalendarName}
                    onChange={(e) => setGoogleCalendarName(e.target.value)}
                    placeholder={DEFAULT_GOOGLE_CALENDAR_NAME}
                    data-testid="google-cal-name-input"
                  />
                  <p className="text-xs text-muted-foreground">
                    {t('settings.calendar.nameHint')}
                  </p>
                </div>

                <Separator />

                <div className="space-y-3">
                  <AlertDialog>
                    <AlertDialogTrigger asChild>
                      <Button
                        variant="outline"
                        disabled={calendarBusy || !user?.google_calendar_id}
                        className="gap-2 border-destructive/40 text-destructive hover:text-destructive"
                        data-testid="google-cal-delete-past-btn"
                      >
                        {t('settings.calendar.deletePast')}
                      </Button>
                    </AlertDialogTrigger>
                    <AlertDialogContent>
                      <AlertDialogHeader>
                        <AlertDialogTitle>{t('settings.calendar.deletePastTitle')}</AlertDialogTitle>
                        <AlertDialogDescription>
                          {t('settings.calendar.deletePastText')}
                        </AlertDialogDescription>
                      </AlertDialogHeader>
                      <AlertDialogFooter>
                        <AlertDialogCancel>{t('common.cancel')}</AlertDialogCancel>
                        <AlertDialogAction onClick={handleDeletePastEvents}>
                          {t('common.delete')}
                        </AlertDialogAction>
                      </AlertDialogFooter>
                    </AlertDialogContent>
                  </AlertDialog>

                  <AlertDialog>
                    <AlertDialogTrigger asChild>
                      <Button
                        variant="destructive"
                        disabled={calendarBusy || !user?.google_calendar_id}
                        className="gap-2"
                        data-testid="google-cal-delete-btn"
                      >
                        {t('settings.calendar.deleteCalendar')}
                      </Button>
                    </AlertDialogTrigger>
                    <AlertDialogContent>
                      <AlertDialogHeader>
                        <AlertDialogTitle>{t('settings.calendar.deleteCalendarTitle')}</AlertDialogTitle>
                        <AlertDialogDescription>
                          {t('settings.calendar.deleteCalendarText')}
                        </AlertDialogDescription>
                      </AlertDialogHeader>
                      <AlertDialogFooter>
                        <AlertDialogCancel>{t('common.cancel')}</AlertDialogCancel>
                        <AlertDialogAction onClick={handleDeleteCalendar}>
                          {t('settings.calendar.deleteCalendar')}
                        </AlertDialogAction>
                      </AlertDialogFooter>
                    </AlertDialogContent>
                  </AlertDialog>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      )}

      {/* Notifications */}
      <Card className="bg-card border-border">
        <CardHeader>
          <CardTitle className="text-xl flex items-center gap-2">
            <Bell className="h-5 w-5" /> {t('notifications.title')}
          </CardTitle>
          <CardDescription>
            {t('settings.notifications.description')}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-foreground">{t('settings.notifications.inApp')}</p>
              <p className="text-sm text-muted-foreground">{t('settings.notifications.inAppHint')}</p>
            </div>
            <Switch checked disabled />
          </div>

          <Separator />

          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-foreground">{t('settings.notifications.email')}</p>
              <p className="text-sm text-muted-foreground">{t('settings.notifications.emailHint')}</p>
            </div>
            <Switch
              checked={emailNotifications}
              onCheckedChange={setEmailNotifications}
              data-testid="email-notifications-toggle"
            />
          </div>
        </CardContent>
      </Card>

      {/* Theme */}
      <Card className="bg-card border-border">
        <CardHeader>
          <CardTitle className="text-xl flex items-center gap-2">
            <Palette className="h-5 w-5" /> {t('settings.appearance.title')}
          </CardTitle>
          <CardDescription>
            {t('settings.appearance.description')}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="font-medium text-foreground">{t('language.label')}</p>
              <p className="text-sm text-muted-foreground">{t('language.description')}</p>
            </div>
            <Select value={i18n.resolvedLanguage} onValueChange={(code) => void i18n.changeLanguage(code)}>
              <SelectTrigger className="w-36" data-testid="language-select" aria-label={t('language.label')}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {LANGUAGES.map((language) => (
                  <SelectItem key={language.code} value={language.code}>{language.name}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <Separator />

          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-foreground">{t('settings.appearance.darkMode')}</p>
              <p className="text-sm text-muted-foreground">{t('settings.appearance.darkModeHint')}</p>
            </div>
            <Switch
              checked={themePreference === 'dark'}
              onCheckedChange={(checked) => setThemePreference(checked ? 'dark' : 'light')}
              data-testid="theme-toggle"
            />
          </div>
          <p className="text-xs text-muted-foreground -mt-4">
            {t('settings.appearance.lightModeNote')}
          </p>

          <Separator />

          <div className="space-y-3">
            <div>
              <p className="font-medium text-foreground">{t('settings.appearance.color')}</p>
              <p className="text-sm text-muted-foreground">{t('settings.appearance.colorHint')}</p>
            </div>
            <div className="flex items-center gap-3 flex-wrap">
              {PRESET_COLORS.map((color) => (
                <button
                  key={color.value}
                  type="button"
                  title={t(color.label)}
                  onClick={() => setPreferredColor(color.value)}
                  className="h-8 w-8 rounded-full transition-transform hover:scale-110 focus:outline-none"
                  style={{
                    backgroundColor: color.value,
                    boxShadow: preferredColor === color.value
                      ? `0 0 0 3px var(--background), 0 0 0 5px ${color.value}`
                      : 'none',
                  }}
                />
              ))}
              <div
                className="h-8 w-8 rounded-full border-2 border-dashed border-border flex items-center justify-center overflow-hidden"
                style={{ backgroundColor: PRESET_COLORS.some(c => c.value === preferredColor) ? 'transparent' : preferredColor }}
                title={t('settings.appearance.customColor')}
              >
                <input
                  type="color"
                  value={preferredColor}
                  onChange={(e) => setPreferredColor(e.target.value)}
                  className="opacity-0 absolute w-8 h-8 cursor-pointer"
                  title={t('settings.appearance.pickColor')}
                />
                <Palette className="h-3.5 w-3.5 text-muted-foreground pointer-events-none" />
              </div>
            </div>
            <div className="flex items-center gap-2 mt-1">
              <div
                className="h-9 w-9 rounded-full flex items-center justify-center text-sm font-medium text-white ring-2 ring-offset-2 ring-offset-background"
                style={{ backgroundColor: preferredColor }}
              >
                {(user?.nickname || '?')[0].toUpperCase()}
              </div>
              <span className="text-xs text-muted-foreground">{t('settings.appearance.preview')}</span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Save Button */}
      <div className="flex justify-end">
        <Button
          onClick={handleSaveProfile}
          disabled={saving}
          className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2"
          data-testid="save-settings-btn"
        >
          <Save className="h-4 w-4" />
          {saving ? t('settings.saving') : t('settings.save')}
        </Button>
      </div>

      <ClearLibraryCard />

      <SignOutEverywhereCard />

      <DeleteAccountCard />
    </div>
  );
};

export default SettingsPage;
