// Step 5: review and an optional response deadline. Renders the state of useCreateSessionForm (F5-03).
import { t } from 'i18next';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Label } from '../ui/label';
import { Calendar } from '../ui/calendar';
import { ArrowLeft, Check } from 'lucide-react';
import { format, startOfDay } from 'date-fns';
import { WEEK_STARTS_ON } from './dates';
import type { CreateSessionForm } from './useCreateSessionForm';
import { formatDate } from '@/i18n/dates';

export const StepReview = ({ availableGames, creating, dateSelectionType, deadline, deadlineCalendarDefaultMonth, fixedDate, fixedGameId, gameSelectionType, groups, handleSubmit, latestSessionDateKey, selectedDates, selectedGameIds, selectedGroup, setDeadline, setStep }: Pick<CreateSessionForm, 'availableGames' | 'creating' | 'dateSelectionType' | 'deadline' | 'deadlineCalendarDefaultMonth' | 'fixedDate' | 'fixedGameId' | 'gameSelectionType' | 'groups' | 'handleSubmit' | 'latestSessionDateKey' | 'selectedDates' | 'selectedGameIds' | 'selectedGroup' | 'setDeadline' | 'setStep'>) => (
  <Card className="bg-card border-border">
    <CardHeader>
      <CardTitle className="text-xl flex items-center gap-2">
        <Check className="h-5 w-5" /> {t('wizard.review.title')}
      </CardTitle>
      <CardDescription>
        {t('wizard.review.description')}
      </CardDescription>
    </CardHeader>
    <CardContent className="space-y-6">
      {/* Summary */}
      <div className="space-y-4">
        <div className="p-4 rounded-lg bg-secondary/50">
          <p className="text-sm text-muted-foreground">{t('wizard.steps.group')}</p>
          <p className="font-medium text-foreground">
            {groups.find(g => g.id === selectedGroup)?.name}
          </p>
        </div>
        
        <div className="p-4 rounded-lg bg-secondary/50">
          <p className="text-sm text-muted-foreground">{t('session.date')}</p>
          <p className="font-medium text-foreground">
            {dateSelectionType === 'fixed' 
              ? (fixedDate ? formatDate(fixedDate, 'PPP') : t('wizard.review.notSet'))
              : t('wizard.review.pollWith', { count: selectedDates.length })}
          </p>
        </div>
        
        <div className="p-4 rounded-lg bg-secondary/50">
          <p className="text-sm text-muted-foreground">{t('session.game')}</p>
          <p className="font-medium text-foreground">
            {gameSelectionType === 'fixed' 
              ? (availableGames.find(g => g.id === fixedGameId)?.canonical_name || t('wizard.review.notSet'))
              : t('wizard.review.pollWith', { count: selectedGameIds.length })}
          </p>
        </div>
      </div>

      {/* Optional Deadline */}
      <div className="space-y-2">
        <Label>
          {t('wizard.review.deadline')}
          {deadline && (
            <span className="ml-2 text-primary font-semibold">{formatDate(deadline, 'dayShort')}</span>
          )}
        </Label>
        <Calendar
          mode="single"
          selected={deadline ?? undefined}
          onSelect={(date) => setDeadline(date ?? null)}
          weekStartsOn={WEEK_STARTS_ON}
          defaultMonth={deadlineCalendarDefaultMonth}
          disabled={(date) => {
            if (date < startOfDay(new Date())) return true;
            if (latestSessionDateKey && format(date, 'yyyy-MM-dd') < latestSessionDateKey) return true;
            return false;
          }}
          modifiers={{
            proposedSessionDay: dateSelectionType === 'fixed'
              ? (fixedDate ? [fixedDate] : [])
              : selectedDates,
          }}
          modifiersClassNames={{
            proposedSessionDay: 'ring-2 ring-inset ring-amber-400/70 text-amber-300 font-semibold rounded-md',
          }}
          className="rounded-lg border border-border w-full"
          classNames={{
            months: "w-full",
            month: "w-full",
            table: "w-full border-collapse",
            head_row: "flex w-full",
            head_cell: "text-muted-foreground flex-1 font-normal text-sm text-center",
            row: "flex w-full mt-1",
            cell: "flex-1 relative p-0 text-center focus-within:relative focus-within:z-20 [&:has([aria-selected])]:bg-primary/20 [&:has([aria-selected])]:rounded-md",
            day: "w-full h-10 p-0 font-normal aria-selected:opacity-100 rounded-md text-base",
            day_selected: "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground",
            day_today: "bg-accent text-accent-foreground font-bold",
            day_disabled: "text-muted-foreground opacity-30",
            day_outside: "text-muted-foreground opacity-40",
          }}
        />
        <p className="text-xs text-muted-foreground flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-sm ring-2 ring-inset ring-amber-400/70" />
          {dateSelectionType === 'fixed' ? t('wizard.review.proposedDay') : t('wizard.review.proposedDays')}
        </p>
      </div>

      <div className="flex justify-between pt-4">
        <Button
          variant="outline"
          onClick={() => setStep(4)}
          className="rounded-full gap-2"
        >
          <ArrowLeft className="h-4 w-4" /> {t('common.back')}
        </Button>
        <Button
          onClick={handleSubmit}
          disabled={creating}
          className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2"
          data-testid="create-session-submit-btn"
        >
          {creating ? t('groups.creating') : t('session.createSession')}
        </Button>
      </div>
    </CardContent>
  </Card>
);
