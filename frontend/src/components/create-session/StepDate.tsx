// Step 3: a fixed date or a poll of dates. Renders the state of useCreateSessionForm (F5-03).
import { t } from 'i18next';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Label } from '../ui/label';
import { RadioGroup, RadioGroupItem } from '../ui/radio-group';
import { Calendar } from '../ui/calendar';
import { ArrowLeft, ArrowRight, Calendar as CalendarIcon, Clock, X } from 'lucide-react';
import { format } from 'date-fns';
import { cn } from '../../lib/utils';
import { getRemainingCurrentWeek, getNextWeek, WEEK_STARTS_ON, formatTime } from './dates';
import { TimeInput } from './TimeInput';
import type { CreateSessionForm } from './useCreateSessionForm';
import { formatDate } from '@/i18n/dates';

export const StepDate = ({ canProceedStep3, dateSelectionType, dateTimes, fixedDate, fixedTime, globalPollTime, selectedDates, setDateSelectionType, setDateTimes, setFixedDate, setFixedTime, setGlobalPollTime, setSelectedDates, setShowFixedTime, setShowGlobalPollTime, setShowPerDayTimes, setStep, showFixedTime, showGlobalPollTime, showPerDayTimes }: Pick<CreateSessionForm, 'canProceedStep3' | 'dateSelectionType' | 'dateTimes' | 'fixedDate' | 'fixedTime' | 'globalPollTime' | 'selectedDates' | 'setDateSelectionType' | 'setDateTimes' | 'setFixedDate' | 'setFixedTime' | 'setGlobalPollTime' | 'setSelectedDates' | 'setShowFixedTime' | 'setShowGlobalPollTime' | 'setShowPerDayTimes' | 'setStep' | 'showFixedTime' | 'showGlobalPollTime' | 'showPerDayTimes'>) => (
  <Card className="bg-card border-border">
    <CardHeader>
      <CardTitle className="text-xl flex items-center gap-2">
        <CalendarIcon className="h-5 w-5" /> {t('wizard.date.title')}
      </CardTitle>
      <CardDescription>
        {t('wizard.date.description')}
      </CardDescription>
    </CardHeader>
    <CardContent className="space-y-6">
      <RadioGroup value={dateSelectionType} onValueChange={setDateSelectionType}>
        <div className="grid grid-cols-2 gap-4">
          <div 
            className={cn(
              "p-4 rounded-lg border cursor-pointer transition-colors",
              dateSelectionType === 'fixed' ? "border-primary bg-primary/10" : "border-border"
            )}
            onClick={() => setDateSelectionType('fixed')}
          >
            <RadioGroupItem value="fixed" id="date-fixed" className="sr-only" />
            <Label htmlFor="date-fixed" className="cursor-pointer">
              <p className="font-medium text-foreground">{t('wizard.date.fixed')}</p>
              <p className="text-sm text-muted-foreground">{t('wizard.date.fixedHint')}</p>
            </Label>
          </div>
          <div 
            className={cn(
              "p-4 rounded-lg border cursor-pointer transition-colors",
              dateSelectionType === 'poll' ? "border-primary bg-primary/10" : "border-border"
            )}
            onClick={() => setDateSelectionType('poll')}
          >
            <RadioGroupItem value="poll" id="date-poll" className="sr-only" />
            <Label htmlFor="date-poll" className="cursor-pointer">
              <p className="font-medium text-foreground">{t('wizard.date.poll')}</p>
              <p className="text-sm text-muted-foreground">{t('wizard.date.pollHint')}</p>
            </Label>
          </div>
        </div>
      </RadioGroup>

      {dateSelectionType === 'fixed' ? (
        <div className="space-y-3">
          <Label>
            {t('wizard.date.select')}
            {fixedDate && (
              <span className="ml-2 text-primary font-semibold">
                {formatDate(fixedDate, 'dayShort')}
                {fixedTime && <span className="ml-1">• {formatTime(fixedTime)}</span>}
              </span>
            )}
          </Label>
          <Calendar
            mode="single"
            selected={fixedDate ?? undefined}
            onSelect={(date) => setFixedDate(date ?? null)}
            weekStartsOn={WEEK_STARTS_ON}
            disabled={(date) => date < new Date(new Date().setHours(0, 0, 0, 0))}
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
            data-testid="fixed-date-picker"
          />
          {fixedDate && (
            showFixedTime ? (
              <div className="flex items-center gap-2 p-3 rounded-lg bg-secondary/50">
                <Clock className="h-4 w-4 text-muted-foreground shrink-0" />
                <span className="text-sm flex-1">{t('wizard.date.gameTime')}</span>
                <TimeInput value={fixedTime} onChange={setFixedTime} />
                <button
                  type="button"
                  onClick={() => { setShowFixedTime(false); setFixedTime(''); }}
                  className="text-muted-foreground hover:text-foreground transition-colors"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setShowFixedTime(true)}
                className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
              >
                <Clock className="h-4 w-4" /> {t('wizard.date.addTime')}
              </button>
            )
          )}
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <Label>
              {t('wizard.date.tapDays')}
              {selectedDates.length > 0 && (
                <span className="ml-2 text-primary font-semibold">{t('wizard.date.selectedCount', { count: selectedDates.length })}</span>
              )}
            </Label>
            <div className="flex items-center gap-2">
              {[
                { label: t('wizard.date.currentWeek'), getDays: getRemainingCurrentWeek },
                { label: t('wizard.date.nextWeek'),    getDays: getNextWeek },
              ].map(({ label, getDays }) => {
                const days = getDays();
                const keys = days.map(d => format(d, 'yyyy-MM-dd'));
                const existingKeys = selectedDates.map(d => format(d, 'yyyy-MM-dd'));
                const allSelected = keys.every(k => existingKeys.includes(k));
                return (
                  <button
                    key={label}
                    type="button"
                    onClick={() => {
                      if (allSelected) {
                        setSelectedDates(selectedDates.filter(d => !keys.includes(format(d, 'yyyy-MM-dd'))));
                      } else {
                        const merged = [...selectedDates];
                        days.forEach(d => {
                          if (!existingKeys.includes(format(d, 'yyyy-MM-dd'))) merged.push(d);
                        });
                        setSelectedDates(merged);
                      }
                    }}
                    className={cn(
                      "px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors shrink-0",
                      allSelected
                        ? "bg-primary/20 border-primary text-primary"
                        : "border-border text-muted-foreground hover:border-primary/50 hover:text-foreground"
                    )}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Multi-select calendar — full width, touch-friendly */}
          <Calendar
            mode="multiple"
            selected={selectedDates}
            onSelect={(dates) => setSelectedDates(dates ?? [])}
            weekStartsOn={WEEK_STARTS_ON}
            disabled={(date) => date < new Date(new Date().setHours(0,0,0,0))}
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
            data-testid="date-poll-calendar"
          />

          {/* Time controls (shown only when dates are selected) */}
          {selectedDates.length > 0 && (
            <div className="space-y-3 pt-1">
              {showGlobalPollTime ? (
                <>
                  {/* Global time input */}
                  <div className="flex items-center gap-2 p-3 rounded-lg bg-secondary/50">
                    <Clock className="h-4 w-4 text-muted-foreground shrink-0" />
                    <span className="text-sm flex-1">{t('wizard.date.timeAll')}</span>
                    <TimeInput value={globalPollTime} onChange={setGlobalPollTime} />
                    <button
                      type="button"
                      onClick={() => { setShowGlobalPollTime(false); setGlobalPollTime(''); setShowPerDayTimes(false); }}
                      className="text-muted-foreground hover:text-foreground transition-colors"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>

                  {/* Compact date list (visible only when time section is open) */}
                  <div className="space-y-1">
                    {[...selectedDates].sort((a, b) => a.getTime() - b.getTime()).map((date) => {
                      const key = format(date, 'yyyy-MM-dd');
                      const perDayTime = dateTimes[key];
                      const displayTime = perDayTime || globalPollTime;
                      return (
                        <div key={key} className="flex items-center gap-2 px-3 py-2 rounded-lg bg-secondary/30">
                          <span className="text-sm flex-1">{formatDate(date, 'dayShort')}</span>
                          {displayTime && (
                            <span className="text-xs text-muted-foreground flex items-center gap-1">
                              {formatTime(displayTime)}
                              {perDayTime && <span className="text-primary">•</span>}
                            </span>
                          )}
                          {showPerDayTimes && (
                            <TimeInput
                              value={perDayTime || ''}
                              onChange={(val) => setDateTimes({ ...dateTimes, [key]: val || undefined })}
                            />
                          )}
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedDates(selectedDates.filter(d => format(d, 'yyyy-MM-dd') !== key));
                              const { [key]: _, ...rest } = dateTimes;
                              setDateTimes(rest);
                            }}
                            className="text-destructive hover:text-destructive/80 transition-colors shrink-0"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      );
                    })}
                  </div>

                  {/* Per-day override toggle */}
                  <button
                    type="button"
                    onClick={() => setShowPerDayTimes(!showPerDayTimes)}
                    className="text-xs text-muted-foreground hover:text-foreground underline underline-offset-2 transition-colors"
                  >
                    {showPerDayTimes ? t('wizard.date.hidePerDay') : t('wizard.date.showPerDay')}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => setShowGlobalPollTime(true)}
                  className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
                >
                  <Clock className="h-4 w-4" /> {t('wizard.date.setTimeAll')}
                </button>
              )}
            </div>
          )}
        </div>
      )}

      <div className="flex justify-between pt-4">
        <Button
          variant="outline"
          onClick={() => setStep(2)}
          className="rounded-full gap-2"
        >
          <ArrowLeft className="h-4 w-4" /> {t('common.back')}
        </Button>
        <Button
          onClick={() => setStep(4)}
          disabled={!canProceedStep3}
          className="rounded-full gap-2"
          data-testid="step3-next-btn"
        >
          {t('common.next')} <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    </CardContent>
  </Card>
);
