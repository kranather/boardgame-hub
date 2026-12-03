// DateSection of the session detail page (F5-04). Renders the state of useSessionDetail.
import { t } from 'i18next';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Calendar } from '../ui/calendar';
import { Calendar as CalendarIcon, ChevronDown, Pencil } from 'lucide-react';
import { startOfDay } from 'date-fns';
import { cn } from '../../lib/utils';
import type { SessionDetail } from './useSessionDetail';
import { formatDate } from '@/i18n/dates';

export const DateSection = ({ calendarDefaultMonth, calendarDisabled, calendarModifierClassNames, calendarModifiers, cancelDateEdit, dateEditMode, dateVoteCountByDayKey, handleCalendarDayClick, handleSaveDateChanges, isAdmin, pendingAddDates, pendingChangeCount, pendingRemoveDateIds, pollOptions, selectedDateOptions, session, setDateEditMode, setShowDateList, showDateList }: Pick<SessionDetail, 'calendarDefaultMonth' | 'calendarDisabled' | 'calendarModifierClassNames' | 'calendarModifiers' | 'cancelDateEdit' | 'dateEditMode' | 'dateVoteCountByDayKey' | 'handleCalendarDayClick' | 'handleSaveDateChanges' | 'isAdmin' | 'pendingAddDates' | 'pendingChangeCount' | 'pendingRemoveDateIds' | 'pollOptions' | 'selectedDateOptions' | 'session' | 'setDateEditMode' | 'setShowDateList' | 'showDateList'>) => (
  <Card className="bg-card border-border">
    <CardHeader>
      <div className="flex items-start justify-between gap-2">
        <div>
          <CardTitle className="text-xl flex items-center gap-2">
            <CalendarIcon className="h-5 w-5" /> {t('session.date')}
          </CardTitle>
          <CardDescription className="mt-1">
            {session.date_selection_type === 'fixed'
              ? t('session.fixedDate')
              : dateEditMode
                ? t('session.tapEdit')
                : t('session.tapVote')}
          </CardDescription>
        </div>
        {/* Admin: edit / save controls */}
        {isAdmin && session.status === 'voting' && session.date_selection_type !== 'fixed' && (
          <div className="shrink-0">
            {!dateEditMode ? (
              <Button
                variant="outline"
                size="sm"
                className="rounded-full gap-1.5"
                onClick={() => setDateEditMode(true)}
              >
                <Pencil className="h-3.5 w-3.5" /> {t('session.edit')}
              </Button>
            ) : (
              <div className="flex gap-2">
                <Button variant="ghost" size="sm" className="rounded-full" onClick={cancelDateEdit}>
                  {t('common.cancel')}
                </Button>
                <Button
                  size="sm"
                  className="rounded-full"
                  disabled={pendingChangeCount === 0}
                  onClick={handleSaveDateChanges}
                >
                  {t('session.save')}{pendingChangeCount > 0 ? ` (${pendingChangeCount})` : ''}
                </Button>
              </div>
            )}
          </div>
        )}
      </div>
    </CardHeader>
    <CardContent>
      {session.date_selection_type === 'fixed' ? (
        <div className="p-4 rounded-lg bg-secondary/50">
          <p className="font-medium text-foreground">
            {session.fixed_date ? formatDate(new Date(session.fixed_date), 'full') : t('session.noDate')}
          </p>
        </div>
      ) : session.date_poll ? (
        <div className="space-y-3">
          {/* Full-width inline calendar */}
          <Calendar
            defaultMonth={calendarDefaultMonth}
            modifiers={calendarModifiers}
            modifiersClassNames={calendarModifierClassNames}
            disabled={calendarDisabled}
            onDayClick={handleCalendarDayClick}
            components={{
              DayContent: ({ date }) => {
                const count = dateVoteCountByDayKey.get(startOfDay(date).getTime()) ?? 0;
                return (
                  <span className="relative inline-flex items-center justify-center w-full h-full">
                    {date.getDate()}
                    {count > 0 && (
                      <span className="absolute -top-1 -right-1 h-4 min-w-[1rem] px-1 rounded-full bg-primary ring-2 ring-background text-[10px] leading-4 text-primary-foreground font-semibold">
                        {count}
                      </span>
                    )}
                  </span>
                );
              },
            }}
            classNames={{
              months: "flex flex-col w-full",
              month: "w-full space-y-3",
              caption: "flex justify-center pt-1 relative items-center",
              caption_label: "text-sm font-medium",
              table: "w-full border-collapse",
              head_row: "flex w-full",
              head_cell: "flex-1 text-muted-foreground font-normal text-[0.8rem] text-center rounded-md",
              row: "flex w-full mt-1",
              cell: "flex-1 relative p-0 text-center text-sm focus-within:relative focus-within:z-20",
              day: "w-full h-9 p-0 font-normal rounded-md transition-colors hover:bg-accent hover:text-accent-foreground aria-selected:opacity-100 focus-visible:outline-none",
              day_today: "bg-accent text-accent-foreground",
              day_disabled: "text-muted-foreground opacity-30 cursor-not-allowed hover:bg-transparent hover:text-muted-foreground",
              day_outside: "text-muted-foreground opacity-40",
            }}
          />

          {/* Edit mode legend */}
          {dateEditMode && (
            <div className="flex flex-wrap gap-3 text-xs text-muted-foreground px-1">
              <span className="flex items-center gap-1.5">
                <span className="inline-block h-3 w-3 rounded-sm ring-2 ring-inset ring-primary/60" />
                {t('session.legendInPoll')}
              </span>
              <span className="flex items-center gap-1.5">
                <span className="inline-block h-3 w-3 rounded-sm bg-emerald-500/20 ring-2 ring-inset ring-emerald-500/60" />
                {t('session.legendAdded')}
              </span>
              <span className="flex items-center gap-1.5">
                <span className="inline-block h-3 w-3 rounded-sm bg-destructive/20 ring-2 ring-inset ring-destructive/50" />
                {t('session.legendRemoved')}
              </span>
            </div>
          )}

          {/* Collapsible date list */}
          <div>
            <button
              className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition-colors py-1"
              onClick={() => setShowDateList(prev => !prev)}
            >
              <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", showDateList && "rotate-180")} />
              {showDateList
                ? t('session.hideDates')
                : t('session.dateOptions', { count: pollOptions.length })}
            </button>
            {showDateList && (
              <div className="space-y-1 mt-1">
                {pollOptions
                  .slice()
                  .sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime())
                  .map(option => {
                    const voteCount = (session.date_poll?.votes ?? []).filter(v => v.option_id === option.id).length;
                    const isSelected = selectedDateOptions.has(option.id);
                    const isPendingRemove = pendingRemoveDateIds.has(option.id);
                    return (
                      <div
                        key={option.id}
                        className={cn(
                          'flex items-center justify-between px-3 py-1.5 rounded-lg text-sm transition-colors',
                          isPendingRemove
                            ? 'bg-destructive/10 border border-destructive/20 text-destructive line-through'
                            : isSelected
                              ? 'bg-primary/10 border border-primary/30 text-primary'
                              : 'bg-secondary/50 text-foreground'
                        )}
                      >
                        <span className="font-medium">
                          {formatDate(new Date(option.date), 'dayShort')}
                          {option.time && (
                            <span className="ml-1 text-muted-foreground font-normal">· {option.time}</span>
                          )}
                        </span>
                        <span className={cn(
                          'text-xs',
                          isPendingRemove ? 'text-destructive' : isSelected ? 'text-primary' : 'text-muted-foreground'
                        )}>
                          {t('session.votes', { count: voteCount })}
                        </span>
                      </div>
                    );
                  })}
                {pendingAddDates.map((date, i) => (
                  <div
                    key={`pending-${i}`}
                    className="flex items-center justify-between px-3 py-1.5 rounded-lg text-sm bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400"
                  >
                    <span className="font-medium">{formatDate(date, 'dayShort')} <span className="font-normal text-xs">{t('session.pending')}</span></span>
                    <span className="text-xs">{t('session.new')}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <p className="text-muted-foreground">{t('session.noDatePoll')}</p>
      )}
    </CardContent>
  </Card>
);
