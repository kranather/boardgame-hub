import { useState, useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from './ui/dropdown-menu';
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from './ui/sheet';
import { Dice6, LayoutDashboard, Users, Calendar, BookOpen, Settings, Bell, LogOut, Menu, X, ChevronDown } from 'lucide-react';
import { cn } from '../lib/utils';

const ENV = process.env.REACT_APP_ENV?.toLowerCase();
const ENV_CHIP_STYLES = {
  development: 'bg-red-500/20 border-red-400/60 text-red-300',
  testing:     'bg-yellow-500/20 border-yellow-400/60 text-yellow-300',
};
const EnvChip = () => {
  const style = ENV_CHIP_STYLES[ENV];
  if (!style) return null;
  return (
    <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold border ${style}`}>
      {ENV.charAt(0).toUpperCase() + ENV.slice(1)}
    </span>
  );
};

export const Layout = ({ children }) => {
  const { user, api, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState([]);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const fetchNotifications = async () => {
      try {
        const apiInstance = api();
        const response = await apiInstance.get('/notifications?unread_only=true');
        setNotifications(response.data);
      } catch (error) {
        console.error('Failed to fetch notifications');
      }
    };
    fetchNotifications();
    const interval = setInterval(fetchNotifications, 30000);
    return () => clearInterval(interval);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const handleInviteResponse = async (notifId, groupId, accepted) => {
    try {
      await api().post(`/playgroups/${groupId}/invite-response`, {
        notification_id: notifId,
        accepted,
      });
      const response = await api().get('/notifications?unread_only=true');
      setNotifications(response.data);
    } catch (error) {
      console.error('Failed to respond to invite');
    }
  };

  const handleMarkAllRead = async () => {
    try {
      const apiInstance = api();
      await apiInstance.patch('/notifications/read-all');
      setNotifications([]);
    } catch (error) {
      console.error('Failed to mark notifications as read');
    }
  };

  const handleSessionNotifClick = async (notif) => {
    const sessionId = notif.data?.session_id;
    if (!sessionId) return;
    setNotifications((prev) => prev.filter((n) => n.id !== notif.id));
    try {
      await api().patch(`/notifications/${notif.id}/read`);
    } catch (error) {
      console.error('Failed to mark notification as read');
    }
    navigate(`/sessions/${sessionId}`);
  };

  const navItems = [
    { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { path: '/groups', label: 'Groups', icon: Users },
    { path: '/sessions', label: 'Sessions', icon: Calendar },
    { path: '/library', label: 'Library', icon: BookOpen },
  ];

  return (
    <div className="min-h-screen bg-background flex flex-col">
      {/* Top Navigation */}
      <header className="sticky top-0 z-50 glass border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-20 md:h-16">

            {/* Left group: Burger (mobile) + Logo */}
            <div className="flex items-center gap-2">

            {/* Burger — mobile only, TOP-LEFT */}
            <Sheet open={mobileMenuOpen} onOpenChange={setMobileMenuOpen}>
              <SheetTrigger asChild>
                <Button variant="ghost" size="icon" className="md:hidden rounded-full h-12 w-12">
                  <Menu className="h-7 w-7" />
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="w-72 p-0">
                <SheetTitle className="sr-only">Navigation Menu</SheetTitle>
                <div className="flex items-center gap-2 p-5 border-b border-border">
                  <Dice6 className="h-8 w-8 text-primary" />
                  <span className="text-xl font-bold text-foreground">BoardGame Hub</span>
                </div>
                <nav className="p-4 space-y-1">
                  {navItems.map((item) => {
                    const Icon = item.icon;
                    const isActive = location.pathname === item.path || location.pathname.startsWith(item.path + '/');
                    return (
                      <Link
                        key={item.path}
                        to={item.path}
                        onClick={() => setMobileMenuOpen(false)}
                      >
                        <Button
                          variant="ghost"
                          className={cn(
                            "w-full justify-start gap-3 h-14 text-base",
                            isActive && "bg-primary/10 text-primary"
                          )}
                        >
                          <Icon className="h-6 w-6" />
                          {item.label}
                        </Button>
                      </Link>
                    );
                  })}
                  <Link to="/settings" onClick={() => setMobileMenuOpen(false)}>
                    <Button variant="ghost" className="w-full justify-start gap-3 h-14 text-base">
                      <Settings className="h-6 w-6" /> Settings
                    </Button>
                  </Link>
                </nav>
              </SheetContent>
            </Sheet>

            {/* Logo */}
            <Link to="/dashboard" className="flex items-center gap-2">
              <Dice6 className="h-8 w-8 text-primary" />
              <span className="text-xl font-bold text-foreground hidden sm:inline">BoardGame Hub</span>
            </Link>

            </div>{/* end left group */}

            {/* Desktop Navigation */}
            <nav className="hidden md:flex items-center gap-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = location.pathname === item.path || location.pathname.startsWith(item.path + '/');
                return (
                  <Link key={item.path} to={item.path}>
                    <Button
                      variant="ghost"
                      className={cn(
                        "gap-2 rounded-full",
                        isActive && "bg-primary/10 text-primary"
                      )}
                    >
                      <Icon className="h-4 w-4" />
                      {item.label}
                    </Button>
                  </Link>
                );
              })}
            </nav>

            {/* Right Side — Notifications + User Menu */}
            <div className="flex items-center gap-2">
              {/* Notifications */}
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" size="icon" className="relative rounded-full" data-testid="notifications-btn">
                    <Bell className="h-5 w-5" />
                    {notifications.length > 0 && (
                      <Badge className="absolute -top-1 -right-1 h-5 w-5 p-0 flex items-center justify-center text-xs bg-primary">
                        {notifications.length}
                      </Badge>
                    )}
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-[22rem] sm:w-96">
                  <div className="flex items-center justify-between px-3 py-2">
                    <p className="font-semibold">Notifications</p>
                    {notifications.length > 0 && (
                      <Button variant="ghost" size="sm" onClick={handleMarkAllRead}>
                        Mark all read
                      </Button>
                    )}
                  </div>
                  <DropdownMenuSeparator />
                  <div
                    className="max-h-[70vh] sm:max-h-96 overflow-y-auto overscroll-contain"
                    style={{ WebkitOverflowScrolling: 'touch' }}
                  >
                    {notifications.length === 0 ? (
                      <p className="text-sm text-muted-foreground text-center py-4">
                        No new notifications
                      </p>
                    ) : (
                      notifications.slice(0, 10).map((notif) => {
                        if (notif.notification_type === 'group_invite' && notif.data?.group_id) {
                          return (
                            <DropdownMenuItem key={notif.id} className="flex flex-col items-start p-3" onSelect={(e) => e.preventDefault()}>
                              <p className="font-medium text-sm">{notif.title}</p>
                              <p className="text-xs text-muted-foreground mb-2">{notif.message}</p>
                              <div className="flex gap-2 w-full">
                                <Button
                                  size="sm"
                                  className="flex-1 h-7 text-xs"
                                  onClick={() => handleInviteResponse(notif.id, notif.data.group_id, true)}
                                >
                                  Accept
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="flex-1 h-7 text-xs"
                                  onClick={() => handleInviteResponse(notif.id, notif.data.group_id, false)}
                                >
                                  Decline
                                </Button>
                              </div>
                            </DropdownMenuItem>
                          );
                        }
                        const isSessionNotif =
                          (notif.notification_type === 'session_invite' ||
                           notif.notification_type === 'session_cancelled' ||
                           notif.notification_type === 'session_tie_break' ||
                           notif.notification_type === 'session_closed') &&
                          notif.data?.session_id;
                        if (isSessionNotif) {
                          return (
                            <DropdownMenuItem
                              key={notif.id}
                              className="flex flex-col items-start p-3 cursor-pointer"
                              onClick={() => handleSessionNotifClick(notif)}
                            >
                              <p className="font-medium text-sm">{notif.title}</p>
                              <p className="text-xs text-muted-foreground">{notif.message}</p>
                            </DropdownMenuItem>
                          );
                        }
                        return (
                          <DropdownMenuItem key={notif.id} className="flex flex-col items-start p-3">
                            <p className="font-medium text-sm">{notif.title}</p>
                            <p className="text-xs text-muted-foreground">{notif.message}</p>
                          </DropdownMenuItem>
                        );
                      })
                    )}
                  </div>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem asChild className="cursor-pointer justify-center text-sm text-primary focus:text-primary">
                    <Link to="/notifications" data-testid="view-all-notifications">View all notifications</Link>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>

              {/* User Menu */}
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" className="gap-2 rounded-full" data-testid="user-menu-btn">
                    {user?.avatar_url ? (
                      <div
                        className="h-8 w-8 rounded-full overflow-hidden"
                        style={{
                          outline: `2px solid ${user?.preferred_color || 'hsl(var(--primary))'}`,
                          outlineOffset: '2px',
                        }}
                      >
                        <img src={user.avatar_url} alt="" className="h-full w-full object-cover" />
                      </div>
                    ) : (
                      <div
                        className="h-8 w-8 rounded-full flex items-center justify-center text-sm font-medium text-white"
                        style={{ backgroundColor: user?.preferred_color || 'hsl(var(--primary) / 0.2)' }}
                      >
                        {(user?.display_name || user?.nickname || '?')[0].toUpperCase()}
                      </div>
                    )}
                    <span className="hidden sm:inline text-foreground">{user?.display_name || user?.nickname}</span>
                    <ChevronDown className="h-4 w-4 text-muted-foreground" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <div className="px-3 py-2">
                    <p className="font-medium">{user?.display_name || user?.nickname}</p>
                    <p className="text-sm text-muted-foreground">@{user?.nickname}</p>
                  </div>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={() => navigate('/settings')}>
                    <Settings className="h-4 w-4 mr-2" /> Settings
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={handleLogout} className="text-destructive">
                    <LogOut className="h-4 w-4 mr-2" /> Logout
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>

          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-2 sm:px-6 lg:px-8 py-8">
        {children}
      </main>

      {/* Footer */}
      <footer className="border-t border-border py-4 px-4 sm:px-6 lg:px-8 pb-safe">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Dice6 className="h-5 w-5 text-primary" />
            <span className="font-semibold text-foreground text-sm">BoardGame Hub</span>
          </div>
          <div className="flex items-center gap-2">
            <img
              src="https://cf.geekdo-images.com/HZy35cmzmmyV9BarSuk6ug__imagepage/img/FOGhR5OgYhcg-1jdqT5i5W8Xfbg=/fit-in/900x600/filters:no_upscale():strip_icc()/pic7779581.png"
              alt="BoardGameGeek"
              className="h-7 w-auto"
            />
          </div>
          <EnvChip />
          <p className="text-xs text-muted-foreground">
            © 2025 BoardGame Hub. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
};
