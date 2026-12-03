import { useState, useEffect, useMemo } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Badge } from '../components/ui/badge';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '../components/ui/dialog';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from '../components/ui/alert-dialog';
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '../components/ui/dropdown-menu';
import { toast } from 'sonner';
import { Users, ArrowLeft, Link2, Copy, MoreVertical, Shield, UserMinus, Plus, Palette, UserPlus, LogOut, Trash2, Eye, EyeOff } from 'lucide-react';
import { SessionsCalendarView, isSessionPast } from '../components/SessionsCalendarView';

import { toMember } from '../lib/members';
import { errorMessage } from '../lib/api';
import { queryKeys } from '../lib/queryClient';
import { groupSessions } from '../lib/sessionStatus';
import type { GameSession, PlayGroup } from '../lib/types';
const PRESET_COLORS = [
  '#8b5cf6', '#3b82f6', '#06b6d4', '#22c55e',
  '#f59e0b', '#f97316', '#ef4444', '#ec4899', '#64748b',
];

export const PlayGroupDetailPage = () => {
  const { groupId } = useParams();
  const navigate = useNavigate();
  const { user, api } = useAuth();
  const [inviteDialogOpen, setInviteDialogOpen] = useState(false);
  const [newInviteCode, setNewInviteCode] = useState('');
  const [editingName, setEditingName] = useState(false);
  const [newName, setNewName] = useState('');
  const [colorPickerOpen, setColorPickerOpen] = useState(false);
  const [directInviteIdentifier, setDirectInviteIdentifier] = useState('');
  const [directInviteSending, setDirectInviteSending] = useState(false);
  const [showCancelled, setShowCancelled] = useState(false);
  const [leaveOpen, setLeaveOpen] = useState(false);
  const [deleteStep, setDeleteStep] = useState(0); // 0 closed, 1 first confirm, 2 typed confirm
  const [deleteNameInput, setDeleteNameInput] = useState('');
  const [deleting, setDeleting] = useState(false);

  const queryClient = useQueryClient();
  const { data, isLoading: loading, error: loadError } = useQuery({
    queryKey: queryKeys.group(groupId as string),
    queryFn: async (): Promise<{ group: PlayGroup; sessions: GameSession[] }> => {
      const [groupRes, sessionsRes] = await Promise.all([
        api().get(`/playgroups/${groupId}`),
        api().get(`/gamesessions?group_id=${groupId}&include_closed=true`),
      ]);
      return { group: groupRes.data, sessions: sessionsRes.data };
    },
  });
  const group = data?.group ?? null;
  const sessions = data?.sessions ?? [];
  // The members come with nickname, avatar and colour (F4-08, F5-06)
  const members = useMemo(() => (group ? group.members.map((m) => toMember(m)) : []), [group]);

  useEffect(() => {
    if (loadError) {
      toast.error('Failed to load group');
      navigate('/groups');
    }
  }, [loadError, navigate]);

  // the name in the field follows the group, also after a reload
  const groupName = group?.name;
  useEffect(() => {
    if (groupName !== undefined) setNewName(groupName);
  }, [groupName]);

  const fetchGroup = () => queryClient.invalidateQueries({ queryKey: queryKeys.group(groupId as string) });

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
    if (!newName.trim() || newName === group?.name) {
      setEditingName(false);
      return;
    }
    try {
      await api().patch(`/playgroups/${groupId}`, { name: newName });
      queryClient.setQueryData<{ group: PlayGroup; sessions: GameSession[] }>(queryKeys.group(groupId as string), (current) => current && ({
        ...current,
        group: { ...current.group, name: newName },
      }));
      queryClient.invalidateQueries({ queryKey: queryKeys.groups, exact: true });
      setEditingName(false);
      toast.success('Group name updated');
    } catch (error) {
      toast.error('Failed to update group name');
    }
  };

  const handleRemoveMember = async (userId: string) => {
    try {
      await api().delete(`/playgroups/${groupId}/members/${userId}`);
      toast.success('Member removed');
      fetchGroup();
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to remove member'));
    }
  };

  const handlePromoteMember = async (userId: string) => {
    try {
      await api().patch(`/playgroups/${groupId}/members/${userId}/promote`);
      toast.success('Member promoted to admin');
      fetchGroup();
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to promote member'));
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
      // the backend's message, e.g. how long to wait after too many (F4-11)
      toast.error(errorMessage(error, 'Failed to send invite'));
    } finally {
      setDirectInviteSending(false);
    }
  };

  const handleLeaveGroup = async () => {
    try {
      await api().post(`/playgroups/${groupId}/leave`);
      toast.success('You left the group');
      navigate('/groups');
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to leave group'));
    }
  };

  const closeDeleteDialog = () => {
    setDeleteStep(0);
    setDeleteNameInput('');
  };

  const handleDeleteGroup = async () => {
    setDeleting(true);
    try {
      await api().delete(`/playgroups/${groupId}`);
      toast.success('Group deleted');
      navigate('/groups');
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to delete group'));
    } finally {
      setDeleting(false);
      closeDeleteDialog();
    }
  };

  const handleUpdateMyColor = async (color: string) => {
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

  const {
    active: activeSessions,
    closed: closedSessions,
    cancelled: cancelledSessions,
  } = groupSessions(sessions, isSessionPast);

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

      {/* Sessions: tabs by status, each with calendar + list */}
      <Tabs defaultValue="active">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <TabsList>
            <TabsTrigger value="active" data-testid="group-active-tab">
              Active ({activeSessions.length})
            </TabsTrigger>
            <TabsTrigger value="closed" data-testid="group-closed-tab">
              Completed ({closedSessions.length})
            </TabsTrigger>
            {showCancelled && (
              <TabsTrigger value="cancelled" data-testid="group-cancelled-tab">
                Cancelled ({cancelledSessions.length})
              </TabsTrigger>
            )}
          </TabsList>
          <Button
            variant="outline"
            size="sm"
            className="rounded-full gap-2"
            onClick={() => setShowCancelled((v) => !v)}
            data-testid="toggle-cancelled-btn"
          >
            {showCancelled ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            {showCancelled ? 'Hide cancelled' : `Show cancelled (${cancelledSessions.length})`}
          </Button>
        </div>

        <TabsContent value="active" className="mt-6">
          <SessionsCalendarView
            sessions={activeSessions}
            groups={[group]}
            emptyTitle="No Active Sessions"
            emptyDescription="Create a new session for this group."
            createHref={`/sessions/create?group=${groupId}`}
          />
        </TabsContent>

        <TabsContent value="closed" className="mt-6">
          <SessionsCalendarView
            sessions={closedSessions}
            groups={[group]}
            emptyTitle="No Completed Sessions"
            emptyDescription="Past sessions of this group will appear here."
            createHref={`/sessions/create?group=${groupId}`}
          />
        </TabsContent>

        {showCancelled && (
          <TabsContent value="cancelled" className="mt-6">
            <SessionsCalendarView
              sessions={cancelledSessions}
              groups={[group]}
              emptyTitle="No Cancelled Sessions"
              emptyDescription="Cancelled sessions of this group will appear here."
              createHref={`/sessions/create?group=${groupId}`}
            />
          </TabsContent>
        )}
      </Tabs>

      {/* Members */}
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

          {/* Invite controls — admin only, bottom of members panel */}
          {isAdmin && (
            <div className="mt-6 pt-6 border-t border-border space-y-3">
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
        </CardContent>
      </Card>

      {/* Danger zone */}
      <Card className="bg-card border-destructive/40">
        <CardHeader>
          <CardTitle className="text-xl text-destructive">Danger zone</CardTitle>
          <CardDescription>
            {isAdmin
              ? 'Leave the group, or permanently delete it for everyone.'
              : 'Leave this group.'}
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button
            variant="outline"
            className="rounded-full gap-2"
            onClick={() => setLeaveOpen(true)}
            data-testid="leave-group-btn"
          >
            <LogOut className="h-4 w-4" /> Leave group
          </Button>
          {isAdmin && (
            <Button
              variant="destructive"
              className="rounded-full gap-2"
              onClick={() => setDeleteStep(1)}
              data-testid="delete-group-btn"
            >
              <Trash2 className="h-4 w-4" /> Delete group
            </Button>
          )}
        </CardContent>
      </Card>

      {/* Leave group dialog */}
      <AlertDialog open={leaveOpen} onOpenChange={setLeaveOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Leave this group?</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure you want to leave {group.name}? You'll lose access to its sessions.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={handleLeaveGroup} data-testid="leave-group-confirm">
              Leave
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      {/* Delete group — step 1: initial confirm */}
      <AlertDialog open={deleteStep === 1} onOpenChange={(open) => { if (!open && deleteStep === 1) closeDeleteDialog(); }}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this group?</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure you want to delete {group.name}?
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={closeDeleteDialog}>Cancel</AlertDialogCancel>
            {/* Plain Button: AlertDialogAction auto-fires onOpenChange(false),
                which would reset deleteStep to 0 before the state update to 2
                could take effect. */}
            <Button onClick={() => setDeleteStep(2)} data-testid="delete-group-step1-confirm">
              Continue
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      {/* Delete group — step 2: type group name */}
      <AlertDialog open={deleteStep === 2} onOpenChange={(open) => { if (!open) closeDeleteDialog(); }}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Permanently delete {group.name}?</AlertDialogTitle>
            <AlertDialogDescription>
              This will remove everyone else's access to this group. Are you really sure?
              Type the group name <span className="font-semibold text-foreground">{group.name}</span> to confirm.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <Input
            value={deleteNameInput}
            onChange={(e) => setDeleteNameInput(e.target.value)}
            placeholder={group.name}
            autoFocus
            data-testid="delete-group-name-input"
          />
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDeleteGroup}
              disabled={deleteNameInput !== group.name || deleting}
              data-testid="delete-group-final-confirm"
            >
              {deleting ? 'Deleting…' : 'Delete group'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
};

export default PlayGroupDetailPage;
