import { useState, useEffect, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '../components/ui/dialog';
import { toast } from 'sonner';
import { Users, Plus, ArrowRight, UserPlus, Star } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { errorMessage } from '../lib/api';
import { queryKeys } from '../lib/queryClient';
import type { PlayGroup } from '../lib/types';

export const PlayGroupsPage = () => {
  const { t } = useTranslation();
  const { api, user, updateUser } = useAuth();
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [joinDialogOpen, setJoinDialogOpen] = useState(false);
  const [newGroupName, setNewGroupName] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [creating, setCreating] = useState(false);
  const [joining, setJoining] = useState(false);

  const queryClient = useQueryClient();
  const { data: groups = [], isLoading: loading, error: loadError } = useQuery<PlayGroup[]>({
    queryKey: queryKeys.groups,
    queryFn: async () => (await api().get('/playgroups')).data,
  });
  useEffect(() => {
    if (loadError) toast.error(t('groups.loadFailed'));
  }, [loadError, t]);
  const fetchGroups = () => queryClient.invalidateQueries({ queryKey: queryKeys.groups });

  const handleCreateGroup = async (e: FormEvent) => {
    e.preventDefault();
    if (!newGroupName.trim()) return;
    
    setCreating(true);
    try {
      await api().post('/playgroups', { name: newGroupName });
      toast.success(t('groups.created'));
      setNewGroupName('');
      setCreateDialogOpen(false);
      fetchGroups();
    } catch (error) {
      toast.error(errorMessage(error, t('groups.createFailed')));
    } finally {
      setCreating(false);
    }
  };

  const handleJoinGroup = async (e: FormEvent) => {
    e.preventDefault();
    if (!inviteCode.trim()) return;
    
    setJoining(true);
    try {
      await api().post(`/playgroups/join/${inviteCode.toUpperCase()}`);
      toast.success(t('groups.joined'));
      setInviteCode('');
      setJoinDialogOpen(false);
      fetchGroups();
    } catch (error) {
      toast.error(errorMessage(error, t('groups.joinFailed')));
    } finally {
      setJoining(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in" data-testid="playgroups-page">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-foreground">{t('groups.title')}</h1>
          <p className="text-muted-foreground mt-1">
            {t('groups.subtitle')}
          </p>
        </div>
        <div className="flex gap-3">
          <Dialog open={joinDialogOpen} onOpenChange={setJoinDialogOpen}>
            <DialogTrigger asChild>
              <Button variant="outline" className="rounded-full gap-2" data-testid="join-group-btn">
                <UserPlus className="h-4 w-4" /> {t('groups.join')}
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>{t('groups.joinTitle')}</DialogTitle>
                <DialogDescription>
                  {t('groups.joinDescription')}
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={handleJoinGroup} className="space-y-4 mt-4">
                <div className="space-y-2">
                  <Label htmlFor="inviteCode">{t('groups.inviteCode')}</Label>
                  <Input
                    id="inviteCode"
                    placeholder="ABCD1234"
                    value={inviteCode}
                    onChange={(e) => setInviteCode(e.target.value)}
                    className="uppercase"
                    data-testid="invite-code-input"
                  />
                </div>
                <Button 
                  type="submit" 
                  className="w-full rounded-full"
                  disabled={joining}
                  data-testid="join-group-submit-btn"
                >
                  {joining ? t('groups.joining') : t('groups.join')}
                </Button>
              </form>
            </DialogContent>
          </Dialog>

          <Dialog open={createDialogOpen} onOpenChange={setCreateDialogOpen}>
            <DialogTrigger asChild>
              <Button className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2" data-testid="create-group-btn">
                <Plus className="h-4 w-4" /> {t('groups.create')}
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>{t('groups.createTitle')}</DialogTitle>
                <DialogDescription>
                  {t('groups.createDescription')}
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={handleCreateGroup} className="space-y-4 mt-4">
                <div className="space-y-2">
                  <Label htmlFor="groupName">{t('groups.name')}</Label>
                  <Input
                    id="groupName"
                    placeholder={t('groups.namePlaceholder')}
                    value={newGroupName}
                    onChange={(e) => setNewGroupName(e.target.value)}
                    data-testid="group-name-input"
                  />
                </div>
                <Button 
                  type="submit" 
                  className="w-full rounded-full"
                  disabled={creating}
                  data-testid="create-group-submit-btn"
                >
                  {creating ? t('groups.creating') : t('groups.create')}
                </Button>
              </form>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {/* Groups Grid */}
      {groups.length === 0 ? (
        <Card className="bg-card border-border">
          <CardContent className="flex flex-col items-center justify-center py-16">
            <Users className="h-16 w-16 text-muted-foreground mb-4" />
            <h3 className="text-xl font-semibold text-foreground mb-2">{t('groups.none')}</h3>
            <p className="text-muted-foreground text-center max-w-md mb-6">
              {t('groups.noneHint')}
            </p>
            <div className="flex gap-3">
              <Button variant="outline" className="rounded-full" onClick={() => setJoinDialogOpen(true)}>
                <UserPlus className="h-4 w-4 mr-2" /> {t('groups.join')}
              </Button>
              <Button className="rounded-full" onClick={() => setCreateDialogOpen(true)}>
                <Plus className="h-4 w-4 mr-2" /> {t('groups.create')}
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {groups.map((group, index) => (
            <GroupCard key={group.id} group={group} index={index} preferredGroupId={user?.preferred_group_id} onSetPreferred={async (groupId: string) => {
              const newId = user?.preferred_group_id === groupId ? null : groupId;
              try {
                const response = await api().patch('/users/me', { preferred_group_id: newId });
                updateUser(response.data);
              } catch {
                toast.error(t('groups.preferredFailed'));
              }
            }} />
          ))}
        </div>
      )}
    </div>
  );
};

const GroupCard = ({ group, index, preferredGroupId, onSetPreferred }: { group: PlayGroup; index: number; preferredGroupId?: string | null; onSetPreferred: (groupId: string) => void }) => {
  const { t } = useTranslation();
  const adminCount = group.members.filter(m => m.role === 'admin').length;
  const isPreferred = preferredGroupId === group.id;

  return (
    <Link to={`/groups/${group.id}`}>
      <Card
        className="bg-card border-border card-hover cursor-pointer h-full"
        style={{ animationDelay: `${index * 50}ms` }}
      >
        <CardHeader>
          <div className="flex items-start justify-between">
            <div className="h-12 w-12 rounded-lg bg-primary/10 flex items-center justify-center">
              <Users className="h-6 w-6 text-primary" />
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={(e) => { e.preventDefault(); e.stopPropagation(); onSetPreferred(group.id); }}
                className="p-1 rounded-full hover:bg-muted transition-colors"
                title={isPreferred ? t('groups.preferredRemove') : t('groups.preferredSet')}
              >
                <Star className={`h-5 w-5 ${isPreferred ? 'fill-yellow-400 text-yellow-400' : 'text-muted-foreground'}`} />
              </button>
              <ArrowRight className="h-5 w-5 text-muted-foreground" />
            </div>
          </div>
          <CardTitle className="text-xl mt-4">{group.name}</CardTitle>
          <CardDescription>
            {t('groups.memberCount', { count: group.members.length })} • {t('groups.adminCount', { count: adminCount })}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex -space-x-2">
            {group.members.slice(0, 5).map((member, i) => (
              <div 
                key={member.user_id}
                className="h-8 w-8 rounded-full bg-secondary border-2 border-card flex items-center justify-center text-xs font-medium"
              >
                {i + 1}
              </div>
            ))}
            {group.members.length > 5 && (
              <div className="h-8 w-8 rounded-full bg-primary/20 border-2 border-card flex items-center justify-center text-xs font-medium text-primary">
                +{group.members.length - 5}
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </Link>
  );
};

export default PlayGroupsPage;
