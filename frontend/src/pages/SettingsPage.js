import { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Switch } from '../components/ui/switch';
import { Separator } from '../components/ui/separator';
import { toast } from 'sonner';
import { User, Bell, Palette, ExternalLink, Save } from 'lucide-react';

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

export const SettingsPage = () => {
  const { user, api, updateUser } = useAuth();
  const [saving, setSaving] = useState(false);

  // const [displayName, setDisplayName] = useState(user?.display_name || '');
  const [avatarUrl, setAvatarUrl] = useState(user?.avatar_url || '');
  const [bggUsername, setBggUsername] = useState(user?.bgg_username || '');
  const [emailNotifications, setEmailNotifications] = useState(user?.notification_settings?.email_enabled || false);
  const [themePreference, setThemePreference] = useState(user?.theme_preference || 'dark');
  const [preferredColor, setPreferredColor] = useState(user?.preferred_color || PRESET_COLORS[0].value);

  const handleSaveProfile = async () => {
    setSaving(true);
    try {
      const response = await api().patch('/users/me', {
        // display_name: displayName,
        avatar_url: avatarUrl || null,
        bgg_username: bggUsername || null,
        notification_settings: {
          email_enabled: emailNotifications,
          in_app_enabled: true,
        },
        theme_preference: themePreference,
        preferred_color: preferredColor,
      });
      updateUser(response.data);
      toast.success('Settings saved!');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to save settings');
    } finally {
      setSaving(false);
    }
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
                  onError={(e) => e.target.style.display = 'none'}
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
                style={{ backgroundColor: preferredColor, ringColor: preferredColor }}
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
    </div>
  );
};

export default SettingsPage;
