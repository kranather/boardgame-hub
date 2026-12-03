import React from 'react';
import { t } from 'i18next';
import { useTranslation } from 'react-i18next';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '../components/ui/button';
import { ArrowLeft } from 'lucide-react';
import { cn } from '../lib/utils';
import { useCreateSessionForm } from '../components/create-session/useCreateSessionForm';
import { StepGroup } from '../components/create-session/StepGroup';
import { StepParticipants } from '../components/create-session/StepParticipants';
import { StepDate } from '../components/create-session/StepDate';
import { StepGames } from '../components/create-session/StepGames';
import { StepReview } from '../components/create-session/StepReview';

// The wizard: header, progress bar and the step being shown. The state lives
// in useCreateSessionForm, each step in its own component (F5-03).
export const CreateSessionPage = () => {
  useTranslation(); // draws again when the language changes
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const form = useCreateSessionForm({
    preselectedGroup: searchParams.get('group'),
    onCreated: (id) => navigate(`/sessions/${id}`),
  });
  const { step, setStep, maxReachedStep, loading } = form;
  const stepLabels = [t('wizard.steps.group'), t('wizard.steps.participants'), t('wizard.steps.date'), t('wizard.steps.games'), t('wizard.steps.review')];

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-8 animate-fade-in" data-testid="create-session-page">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Button 
          variant="ghost" 
          size="icon"
          onClick={() => navigate('/sessions')}
          className="rounded-full"
        >
          <ArrowLeft className="h-5 w-5" />
        </Button>
        <div>
          <h1 className="text-3xl font-bold text-foreground">{t('wizard.title')}</h1>
          <p className="text-muted-foreground mt-1">
            {t('wizard.step', { step, label: stepLabels[step - 1] })}
          </p>
        </div>
      </div>

      {/* Progress */}
      <div className="flex items-center gap-1 sm:gap-2">
        {[1, 2, 3, 4, 5].map((s) => {
          const isCurrent = s === step;
          const isCompleted = s < step;
          const isReachable = s <= maxReachedStep && s !== step;
          const isClickable = isReachable;

          return (
            <button
              key={s}
              type="button"
              disabled={!isClickable}
              onClick={() => isClickable && setStep(s)}
              className={cn(
                "flex-1 flex flex-col items-center gap-1 group",
                isClickable ? "cursor-pointer" : "cursor-default"
              )}
            >
              <div
                className={cn(
                  "w-full h-2 rounded-full transition-colors",
                  isCurrent && "bg-primary",
                  isCompleted && "bg-primary",
                  isReachable && !isCompleted && "bg-primary/30",
                  !isCurrent && !isCompleted && !isReachable && "bg-secondary",
                  isClickable && "group-hover:bg-primary/50"
                )}
              />
              <span
                className={cn(
                  "text-[10px] sm:text-xs transition-colors",
                  isCurrent && "text-foreground font-medium",
                  isCompleted && "text-foreground",
                  isReachable && !isCompleted && "text-primary/70",
                  !isCurrent && !isCompleted && !isReachable && "text-muted-foreground",
                  isClickable && "group-hover:text-foreground"
                )}
              >
                {stepLabels[s - 1]}
              </span>
            </button>
          );
        })}
      </div>

      {step === 1 && <StepGroup {...form} navigate={navigate} />}
      {step === 2 && <StepParticipants {...form} />}
      {step === 3 && <StepDate {...form} />}
      {step === 4 && <StepGames {...form} navigate={navigate} />}
      {step === 5 && <StepReview {...form} />}
    </div>
  );
};

export default CreateSessionPage;
