import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Badge } from '../components/ui/badge';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '../components/ui/dialog';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from '../components/ui/alert-dialog';
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '../components/ui/dropdown-menu';
import { toast } from 'sonner';
import { Users, ArrowLeft, Link2, Copy, MoreVertical, Shield, UserMinus, Calendar, Plus, Palette, UserPlus, CalendarDays } from 'lucide-react';
import { format } from 'date-fns';

const PRESET_COLORS = [
  '#8b5cf6', '#3b82f6', '#06b6d4', '#22c55e',
  '#f59e0b', '#f97316', '#ef4444', '#ec4899', '#64748b',
];

export const PlayGroupDetailPage = () => {
  const { groupId } = useParams();
  const navigate = useNavigate();
  const { user, api } = useAuth();
  const [group, setGroup] = useState(null);
  const [members, setMembers] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [inviteDialogOpen, setInviteDialogOpen] = useState(false);
  const [newInviteCode, setNewInviteCode] = useState('');
  const [editingName, setEditingName] = useState(false);
  const [newName, setNewName] = useState('');
  const [colorPickerOpen, setColorPickerOpen] = useState(false);
  const [directInviteIdentifier, setDirectInviteIdentifier] = useState('');
  const [directInviteSending, setDirectInviteSending] = useState(false);
  const [calendarToken, setCalendarToken] = useState(user?.calendar_token || null);

  const fetchGroup = async () => {
    try {
      const [groupRes, sessionsRes] = await Promise.all([
        api().get(`/playgroups/${groupId}`),
        api().get(`/gamesessions?group_id=${groupId}&include_closed=true`),
      ]);
      setGroup(groupRes.data);
      setNewName(groupRes.data.name);
      setSessions(sessionsRes.data);
      
      // Fetch member details
      const memberDetails = await Promise.all(
        groupRes.data.members.map(async (m) => {
          try {
            const userRes = await api().get(`/users/${m.user_id}`);
            return { ...m, ...userRes.data };
          } catch {
            return { ...m, display_name: 'Unknown', nickname: 'unknown' };
          }
        })
      );
      setMembers(memberDetails);
    } catch (error) {
      toast.error('Failed to load group');
      navigate('/groups');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchGroup();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [groupId, api]);

  const isAdmin = members.find(m => m.user_id === user?.id)?.role === 'admin';

  const handleCreateInvite = async () => {
    try {
      const response = await api().post(`/playgroups/${groupId}/invitations`);
      setNewInviteCode(response.data.code);
      setInviteDialogOpen(true);
    } catch (error) {
      toast.error('Failed to create invite');
    }
  };

  const handleCopyInvite = () => {
    navigator.clipboard.writeText(newInviteCode);
    toast.success('Invite code copied!');
  };

  const handleUpdateName = async () => {
    if (!newName.trim() || newName === group.name) {
      setEditingName(false);
      return;
    }
    try {
      await api().patch(`/playgroups/${groupId}`, { name: newName });
      setGroup({ ...group, name: newName });
      setEditingName(false);
      toast.success('Group name updated');
    } catch (error) {
      toast.error('Failed to update group name');
    }
  };

  const handleRemoveMember = async (userId) => {
    try {
      await api().delete(`/playgroups/${groupId}/members/${userId}`);
      toast.success('Member removed');
      fetchGroup();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to remove member');
    }
  };

  const handlePromoteMember = async (userId) => {
    try {
      await api().patch(`/playgroups/${groupId}/members/${userId}/promote`);
      toast.success('Member promoted to admin');
      fetchGroup();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to promote member');
    }
  };

  const handleDirectInvite = async () => {
    if (!directInviteIdentifier.trim()) return;
    setDirectInviteSending(true);
    try {
      await api().post(`/playgroups/${groupId}/direct-invite`, {
        identifier: directInviteIdentifier.trim(),
      });
      setDirectInviteIdentifier('');
      toast.success('Invite sent!');
    } catch (error) {
      toast.error('Failed to send invite');
    } finally {
      setDirectInviteSending(false);
    }
  };

  const getCalendarFeedUrl = (token) => {
    const base = process.env.REACT_APP_BACKEND_URL || '';
    return `${base}/api/calendars/${groupId}/feed.ics?token=${token}`;
  };

  const handleSubscribeCalendar = async () => {
    let token = calendarToken;
    if (!token) {
      try {
        const res = await api().post('/users/me/calendar-token');
        token = res.data.calendar_token;
        setCalendarToken(token);
      } catch {
        toast.error('Failed to generate calendar token');
        return;
      }
    }
    const feedUrl = getCalendarFeedUrl(token);
    // webcal:// triggers calendar app subscription on desktop/mobile
    window.open(feedUrl.replace(/^https?/, 'webcal'), '_blank');
  };

  const handleCopyCalendarLink = async () => {
    let token = calendarToken;
    if (!token) {
      try {
        const res = await api().post('/users/me/calendar-token');
        token = res.data.calendar_token;
        setCalendarToken(token);
      } catch {
        toast.error('Failed to generate calendar token');
        return;
      }
    }
    await navigator.clipboard.writeText(getCalendarFeedUrl(token));
    toast.success('Calendar link copied! Paste it in Google Calendar → "Other calendars > From URL"');
  };

  const handleUpdateMyColor = async (color) => {
    try {
      await api().patch(`/playgroups/${groupId}/members/me/color`, { preferred_color: color });
      setColorPickerOpen(false);
      fetchGroup();
    } catch (error) {
      toast.error('Failed to update color');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  if (!group) return null;

  return (
    <div className="space-y-8 animate-fade-in overflow-x-hidden" data-testid="playgroup-detail">
      {/* Header */}
      <div className="space-y-3">
        <div className="flex items-center gap-4 min-w-0">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => navigate('/groups')}
            className="rounded-full shrink-0"
          >
            <ArrowLeft className="h-5 w-5" />
          </Button>
          <div className="min-w-0 flex-1">
            {editingName ? (
              <Input
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleUpdateName()}
                onBlur={handleUpdateName}
                className="text-2xl font-bold h-auto py-1"
                autoFocus
              />
            ) : (
              <h1
                className={`text-3xl font-bold text-foreground truncate ${isAdmin ? 'cursor-pointer hover:text-primary transition-colors' : ''}`}
                onClick={() => isAdmin && setEditingName(true)}
              >
                {group.name}
              </h1>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <Button
            className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2"
            onClick={() => navigate(`/sessions/create?group=${groupId}`)}
            data-testid="create-session-from-group-btn"
          >
            <Plus className="h-4 w-4" /> New Session
          </Button>
          <div className="flex items-center rounded-full border border-border overflow-hidden">
            <Button
              variant="ghost"
              className="rounded-none border-r border-border gap-2 px-3 hover:bg-accent"
              onClick={handleSubscribeCalendar}
              title="Open in your calendar app"
            >
              <CalendarDays className="h-4 w-4 shrink-0" />
              <span>Calendar</span>
            </Button>
            <Button
              variant="ghost"
              className="rounded-none gap-2 px-3 hover:bg-accent"
              onClick={handleCopyCalendarLink}
              title="Copy calendar URL for Google Calendar / Outlook"
            >
              <Copy className="h-4 w-4 shrink-0" />
              <span className="hidden sm:inline">Copy link</span>
            </Button>
          </div>
        </div>
      </div>

      {/* Invite Dialog */}
      <Dialog open={inviteDialogOpen} onOpenChange={setInviteDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Invite Code Created</DialogTitle>
            <DialogDescription>
              Share this code with friends to invite them to the group
            </DialogDescription>
          </DialogHeader>
          <div className="mt-4">
            <div className="flex items-center gap-2">
              <Input
                value={newInviteCode}
                readOnly
                className="font-mono text-lg text-center"
                data-testid="invite-code-display"
              />
              <Button variant="outline" onClick={handleCopyInvite}>
                <Copy className="h-4 w-4" />
              </Button>
            </div>
            <p className="text-sm text-muted-foreground mt-2">
              This code can only be used once
            </p>
          </div>
        </DialogContent>
      </Dialog>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Members Section */}
        <div className="lg:col-span-2">
          <Card className="bg-card border-border">
            <CardHeader>
              <CardTitle className="text-xl flex items-center gap-2">
                <Users className="h-5 w-5" /> Members ({members.length})
              </CardTitle>
              <CardDescription>People in this group</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {members.map((member) => {
                  const isMe = member.user_id === user?.id;
                  const memberColor = member.preferred_color || 'hsl(var(--primary) / 0.2)';
                  return (
                  <div
                    key={member.user_id}
                    className="flex items-center justify-between p-3 rounded-lg bg-secondary/50 min-w-0"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      {member.avatar_url ? (
                        <div
                          className="h-10 w-10 rounded-full overflow-hidden shrink-0"
                          style={{ outline: `2px solid ${memberColor}`, outlineOffset: '2px' }}
                        >
                          <img src={member.avatar_url} alt="" className="h-full w-full object-cover" />
                        </div>
                      ) : (
                        <div
                          className="h-10 w-10 rounded-full flex items-center justify-center text-sm font-medium text-white shrink-0"
                          style={{ backgroundColor: memberColor }}
                        >
                          {(member.display_name || member.nickname || '?')[0].toUpperCase()}
                        </div>
                      )}
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <p className="font-medium text-foreground truncate">
                            {member.display_name || member.nickname}
                          </p>
                          {member.role === 'admin' && (
                            <Badge variant="secondary" className="gap-1 shrink-0">
                              <Shield className="h-3 w-3" /> Admin
                            </Badge>
                          )}
                          {isMe && (
                            <Badge variant="outline" className="shrink-0">You</Badge>
                          )}
                        </div>
                        <p className="text-sm text-muted-foreground truncate">@{member.nickname}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-1">
                      {isMe && (
                        <DropdownMenu open={colorPickerOpen} onOpenChange={setColorPickerOpen}>
                          <DropdownMenuTrigger asChild>
                            <Button variant="ghost" size="icon" className="rounded-full" title="Change your group color">
                              <Palette className="h-4 w-4" />
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end" className="p-3 w-auto">
                            <p className="text-xs text-muted-foreground mb-2 font-medium">Your group color</p>
                            <div className="flex gap-2 flex-wrap w-48">
                              {PRESET_COLORS.map((c) => (
                                <button
                                  key={c}
                                  type="button"
                                  onClick={() => handleUpdateMyColor(c)}
                                  className="h-7 w-7 rounded-full transition-transform hover:scale-110 focus:outline-none"
                                  style={{
                                    backgroundColor: c,
                                    boxShadow: memberColor === c
                                      ? `0 0 0 2px var(--background), 0 0 0 4px ${c}`
                                      : 'none',
                                  }}
                                />
                              ))}
                            </div>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      )}
                      {isAdmin && !isMe && (
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <Button variant="ghost" size="icon" className="rounded-full">
                              <MoreVertical className="h-4 w-4" />
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end">
                            {member.role !== 'admin' && (
                              <DropdownMenuItem onClick={() => handlePromoteMember(member.user_id)}>
                                <Shield className="h-4 w-4 mr-2" /> Promote to Admin
                              </DropdownMenuItem>
                            )}
                            <AlertDialog>
                              <AlertDialogTrigger asChild>
                                <DropdownMenuItem onSelect={(e) => e.preventDefault()} className="text-destructive">
                                  <UserMinus className="h-4 w-4 mr-2" /> Remove Member
                                </DropdownMenuItem>
                              </AlertDialogTrigger>
                              <AlertDialogContent>
                                <AlertDialogHeader>
                                  <AlertDialogTitle>Remove Member</AlertDialogTitle>
                                  <AlertDialogDescription>
                                    Are you sure you want to remove {member.display_name || member.nickname} from the group?
                                  </AlertDialogDescription>
                                </AlertDialogHeader>
                                <AlertDialogFooter>
                                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                                  <AlertDialogAction onClick={() => handleRemoveMember(member.user_id)}>
                                    Remove
                                  </AlertDialogAction>
                                </AlertDialogFooter>
                              </AlertDialogContent>
                            </AlertDialog>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      )}
                    </div>
                  </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Sessions Section */}
        <div>
          <Card className="bg-card border-border">
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <Calendar className="h-5 w-5" /> Sessions
              </CardTitle>
              <CardDescription>Game sessions in this group</CardDescription>
            </CardHeader>
            <CardContent>
              {sessions.length === 0 ? (
                <div className="text-center py-6">
                  <Calendar className="h-10 w-10 mx-auto text-muted-foreground mb-2" />
                  <p className="text-sm text-muted-foreground">No sessions yet</p>
                  <Button 
                    className="mt-3 rounded-full" 
                    variant="outline" 
                    size="sm"
                    onClick={() => navigate(`/sessions/create?group=${groupId}`)}
                  >
                    Create Session
                  </Button>
                </div>
              ) : (
                <div className="space-y-2">
                  {sessions.slice(0, 10).map((session) => (
                    <div
                      key={session.id}
                      className="p-3 rounded-lg bg-secondary/50 hover:bg-secondary cursor-pointer transition-colors w-full min-w-0"
                      onClick={() => navigate(`/sessions/${session.id}`)}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <Badge variant="outline" className={`status-${session.status} border shrink-0`}>
                          {session.status}
                        </Badge>
                        <span className="text-xs text-muted-foreground shrink-0">
                          {format(new Date(session.created_at), 'MMM d')}
                        </span>
                      </div>
                      {session.summary && (
                        <p className="text-sm font-medium text-foreground mt-1 break-words">
                          {session.summary}
                        </p>
                      )}
                      {session.final_date && (
                        <p className="text-xs text-muted-foreground mt-0.5">
                          {format(new Date(session.final_date), 'MMMM d, yyyy')}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Invite section — bottom, admin only */}
      {isAdmin && (
        <div className="space-y-3">
          <div className="flex gap-2 items-end">
            <div className="flex-1 min-w-0">
              <Label className="text-sm text-muted-foreground mb-1 block">Invite by nickname or email</Label>
              <Input
                placeholder="@nickname or email"
                value={directInviteIdentifier}
                onChange={(e) => setDirectInviteIdentifier(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleDirectInvite()}
              />
            </div>
            <Button
              onClick={handleDirectInvite}
              disabled={directInviteSending || !directInviteIdentifier.trim()}
              className="rounded-full gap-2 shrink-0"
            >
              <UserPlus className="h-4 w-4" /> Invite
            </Button>
          </div>
          <Button
            variant="outline"
            className="rounded-full gap-2"
            onClick={handleCreateInvite}
            data-testid="create-invite-btn"
          >
            <Link2 className="h-4 w-4" /> Invite via code
          </Button>
        </div>
      )}
    </div>
  );
};

export default PlayGroupDetailPage;
