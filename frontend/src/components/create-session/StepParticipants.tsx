// Step 2: who is invited. Renders the state of useCreateSessionForm (F5-03).
import { t } from 'i18next';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Checkbox } from '../ui/checkbox';
import { ArrowLeft, ArrowRight, Users } from 'lucide-react';
import { cn } from '../../lib/utils';
import type { CreateSessionForm } from './useCreateSessionForm';

export const StepParticipants = ({ canProceedStep2, groupMemberDetails, selectedParticipants, setSelectedParticipants, setStep, user }: Pick<CreateSessionForm, 'canProceedStep2' | 'groupMemberDetails' | 'selectedParticipants' | 'setSelectedParticipants' | 'setStep' | 'user'>) => (
  <Card className="bg-card border-border">
    <CardHeader>
      <CardTitle className="text-xl flex items-center gap-2">
        <Users className="h-5 w-5" /> {t('wizard.participants.title')}
      </CardTitle>
      <CardDescription>
        {t('wizard.participants.description')}
      </CardDescription>
    </CardHeader>
    <CardContent className="space-y-4">
      {groupMemberDetails.length === 0 ? (
        <div className="flex items-center justify-center py-8">
          <div className="animate-spin rounded-full h-6 w-6 border-2 border-primary border-t-transparent" />
        </div>
      ) : (
        <div className="space-y-2">
          {groupMemberDetails.map(member => {
            const isSelected = selectedParticipants.includes(member.user_id);
            const color = member.preferred_color || 'hsl(var(--primary))';
            const initial = (member.display_name || member.nickname || '?')[0].toUpperCase();
            const isMe = member.user_id === user?.id;
            return (
              <div
                key={member.user_id}
                className={cn(
                  "flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
                  isSelected ? "border-primary bg-primary/10" : "border-border hover:bg-secondary/50"
                )}
                onClick={() => setSelectedParticipants(prev =>
                  isSelected ? prev.filter(id => id !== member.user_id) : [...prev, member.user_id]
                )}
              >
                <Checkbox checked={isSelected} onCheckedChange={() => {}} className="pointer-events-none shrink-0" />
                {member.avatar_url ? (
                  <img src={member.avatar_url} alt="" className="h-8 w-8 rounded-full object-cover shrink-0" />
                ) : (
                  <div
                    className="h-8 w-8 rounded-full flex items-center justify-center text-xs font-medium text-white shrink-0"
                    style={{ backgroundColor: color }}
                  >
                    {initial}
                  </div>
                )}
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-foreground truncate">
                    {member.display_name || member.nickname}
                  </p>
                  {member.role === 'admin' && (
                    <p className="text-xs text-muted-foreground">{t('groupDetail.admin')}</p>
                  )}
                </div>
                {isMe && <span className="text-xs text-muted-foreground shrink-0">{t('groupDetail.you')}</span>}
              </div>
            );
          })}
        </div>
      )}
      <div className="flex justify-between pt-4">
        <Button
          variant="outline"
          onClick={() => setStep(1)}
          className="rounded-full gap-2"
        >
          <ArrowLeft className="h-4 w-4" /> {t('common.back')}
        </Button>
        <Button
          onClick={() => setStep(3)}
          disabled={!canProceedStep2}
          className="rounded-full gap-2"
          data-testid="step2-next-btn"
        >
          {t('common.next')} <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    </CardContent>
  </Card>
);
