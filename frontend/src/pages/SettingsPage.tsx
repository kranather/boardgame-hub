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
  { value: '#8b5cf6', label: 'Purple'  },
  { value: '#3b82f6', label: 'Blue'    },
  { value: '#06b6d4', label: 'Cyan'    },
  { value: '#22c55e', label: 'Green'   },
  { value: '#f59e0b', label: 'Amber'   },
  { value: '#f97316', label: 'Orange'  },
  { value: '#ef4444', label: 'Red'     },
  { value: '#ec4899', label: 'Pink'    },
  { value: '#64748b', label: 'Slate'   },
];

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
      toast.success('Google Calendar authorized');
    } else if (err === 'denied') {
      toast.error('Google Calendar authorization denied');
    }
    if (reauth || err) {
      // Clear the query so the toast doesn't re-fire on re-render.
      searchParams.delete('google_reauth');
      searchParams.delete('google_error');
      setSearchParams(searchParams, { replace: true });
    }
  }, [searchParams, setSearchParams]);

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
      toast.success('Settings saved!');
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to save settings'));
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
      toast.success('Calendar link copied');
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to copy calendar link'));
    }
  };

  const handleOpenInCalendar = async () => {
    try {
      const token = await ensureCalendarToken();
      const httpsUrl = `${BACKEND_URL}/api/calendars/feed.ics?token=${token}`;
      const webcalUrl = httpsUrl.replace(/^https?/, 'webcal');
      window.open(webcalUrl, '_blank', 'noopener');
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to open calendar'));
    }
  };

  const handleRegenerateToken = async () => {
    try {
      const response = await api().post('/users/me/calendar-token');
      updateUser(response.data);
      toast.success('Calendar token regenerated');
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to regenerate token'));
    }
  };

  const handleDeletePastEvents = async () => {
    setCalendarBusy(true);
    try {
      const response = await api().post('/users/me/google-calendar/delete-past-events');
      const deleted = response.data?.deleted ?? 0;
      toast.success(
        deleted === 0 ? 'No past events to delete' : `Deleted ${deleted} past event${deleted === 1 ? '' : 's'}`,
      );
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to delete past events'));
    } finally {
      setCalendarBusy(false);
    }
  };

  const handleDeleteCalendar = async () => {
    setCalendarBusy(true);
    try {
      const response = await api().delete('/users/me/google-calendar');
      updateUser(response.data);
      toast.success('Google Calendar deleted');
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to delete calendar'));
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
        <h1 className="text-3xl font-bold text-foreground">Settings</h1>
        <p className="text-muted-foreground mt-1">
          Manage your account preferences
        </p>
      </div>

      {/* Profile Section */}
      <Card className="bg-card border-border">
        <CardHeader>
          <CardTitle className="text-xl flex items-center gap-2">
            <User className="h-5 w-5" /> Profile
          </CardTitle>
          <CardDescription>
            Your public profile information
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="space-y-2">
            <Label htmlFor="email">Email</Label>
            <Input
              id="email"
              value={user?.email || ''}
              disabled
              className="bg-secondary/50"
            />
            <p className="text-xs text-muted-foreground">Email cannot be changed</p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="nickname">Nickname</Label>
            <Input
              id="nickname"
              value={user?.nickname || ''}
              disabled
              className="bg-secondary/50"
            />
            <p className="text-xs text-muted-foreground">Nickname is permanent and cannot be changed</p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="avatarUrl">Avatar URL</Label>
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
                  alt="Avatar preview"
                  className="h-12 w-12 rounded-full object-cover border border-border"
                  onError={(e) => { e.currentTarget.style.display = 'none'; }}
                />
                <span className="text-sm text-muted-foreground">Preview</span>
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
            Link your BGG account to import your collection
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="bggUsername">BGG Username</Label>
            <Input
              id="bggUsername"
              value={bggUsername}
              onChange={(e) => setBggUsername(e.target.value)}
              placeholder="Your BoardGameGeek username"
              data-testid="bgg-username-input"
            />
            <p className="text-xs text-muted-foreground">
              Used to import your collection from BoardGameGeek
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Calendar Feed (ICS) */}
      <Card className="bg-card border-border" data-testid="ics-feed-card">
        <CardHeader>
          <CardTitle className="text-xl flex items-center gap-2">
            <CalendarDays className="h-5 w-5" /> Calendar Feed (ICS)
          </CardTitle>
          <CardDescription>
            Subscribe to this link from any calendar app (Apple Calendar, Google Calendar, Outlook…).
            The feed aggregates sessions from every group you belong to.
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
              <ExternalLink className="h-4 w-4" /> Open in calendar app
            </Button>
            <Button
              variant="outline"
              onClick={handleCopyFeedUrl}
              className="gap-2"
              data-testid="ics-copy-btn"
            >
              <Copy className="h-4 w-4" /> Copy link
            </Button>
          </div>

          {feedUrl && (
            <div className="space-y-2">
              <Label htmlFor="feedUrl" className="text-xs">Feed URL</Label>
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
              <p className="font-medium text-foreground text-sm">Regenerate token</p>
              <p className="text-xs text-muted-foreground">
                Invalidates the current link. Existing calendar subscriptions will stop receiving updates.
              </p>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={handleRegenerateToken}
              className="gap-2 shrink-0"
              data-testid="ics-regen-btn"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Regenerate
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
              Push sessions directly to a dedicated calendar on your Google account.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            {!hasCalendarScope ? (
              <div className="space-y-3">
                <p className="text-sm text-muted-foreground">
                  Grant access to let BoardGameHub create and manage a dedicated calendar on
                  your Google account. The app never reads or writes any other calendar.
                </p>
                <Button
                  onClick={handleReauthorize}
                  className="gap-2"
                  data-testid="google-cal-authorize-btn"
                >
                  <ExternalLink className="h-4 w-4" /> Authorize now
                </Button>
              </div>
            ) : (
              <>
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium text-foreground">Enable integration</p>
                    <p className="text-sm text-muted-foreground">
                      When off, no new events are pushed. Existing events are left untouched.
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
                  <Label htmlFor="gcal-name">Calendar name</Label>
                  <Input
                    id="gcal-name"
                    value={googleCalendarName}
                    onChange={(e) => setGoogleCalendarName(e.target.value)}
                    placeholder={DEFAULT_GOOGLE_CALENDAR_NAME}
                    data-testid="google-cal-name-input"
                  />
                  <p className="text-xs text-muted-foreground">
                    Shown in Google Calendar. Saving the settings propagates the rename.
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
                        Delete past events
                      </Button>
                    </AlertDialogTrigger>
                    <AlertDialogContent>
                      <AlertDialogHeader>
                        <AlertDialogTitle>Delete past events?</AlertDialogTitle>
                        <AlertDialogDescription>
                          Every event already ended on your BoardGameHub calendar will be removed.
                          Future sessions are not touched.
                        </AlertDialogDescription>
                      </AlertDialogHeader>
                      <AlertDialogFooter>
                        <AlertDialogCancel>Cancel</AlertDialogCancel>
                        <AlertDialogAction onClick={handleDeletePastEvents}>
                          Delete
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
                        Delete calendar
                      </Button>
                    </AlertDialogTrigger>
                    <AlertDialogContent>
                      <AlertDialogHeader>
                        <AlertDialogTitle>Delete the BoardGameHub calendar?</AlertDialogTitle>
                        <AlertDialogDescription>
                          The entire calendar (and every event in it) will be removed from your Google account.
                          A fresh calendar is recreated on the next session you participate in.
                        </AlertDialogDescription>
                      </AlertDialogHeader>
                      <AlertDialogFooter>
                        <AlertDialogCancel>Cancel</AlertDialogCancel>
                        <AlertDialogAction onClick={handleDeleteCalendar}>
                          Delete calendar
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
            <Bell className="h-5 w-5" /> Notifications
          </CardTitle>
          <CardDescription>
            Configure how you want to be notified
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-foreground">In-App Notifications</p>
              <p className="text-sm text-muted-foreground">Always enabled for important updates</p>
            </div>
            <Switch checked disabled />
          </div>

          <Separator />

          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-foreground">Email Notifications</p>
              <p className="text-sm text-muted-foreground">Receive updates via email (MOCK)</p>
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
            <Palette className="h-5 w-5" /> Appearance
          </CardTitle>
          <CardDescription>
            Customize how the app looks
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
              <p className="font-medium text-foreground">Dark Mode</p>
              <p className="text-sm text-muted-foreground">Use dark theme</p>
            </div>
            <Switch
              checked={themePreference === 'dark'}
              onCheckedChange={(checked) => setThemePreference(checked ? 'dark' : 'light')}
              data-testid="theme-toggle"
            />
          </div>
          <p className="text-xs text-muted-foreground -mt-4">
            Note: Light mode is not fully implemented yet. Dark mode is recommended.
          </p>

          <Separator />

          <div className="space-y-3">
            <div>
              <p className="font-medium text-foreground">Player Color</p>
              <p className="text-sm text-muted-foreground">It’s your favorite color! It will make you stand out in game groups!</p>
            </div>
            <div className="flex items-center gap-3 flex-wrap">
              {PRESET_COLORS.map((color) => (
                <button
                  key={color.value}
                  type="button"
                  title={color.label}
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
                title="Custom color"
              >
                <input
                  type="color"
                  value={preferredColor}
                  onChange={(e) => setPreferredColor(e.target.value)}
                  className="opacity-0 absolute w-8 h-8 cursor-pointer"
                  title="Pick a custom color"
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
              <span className="text-xs text-muted-foreground">Preview</span>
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
          {saving ? 'Saving...' : 'Save Changes'}
        </Button>
      </div>

      <SignOutEverywhereCard />

      <DeleteAccountCard />
    </div>
  );
};

export default SettingsPage;
