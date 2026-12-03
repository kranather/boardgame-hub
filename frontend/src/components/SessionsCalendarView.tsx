import { useState, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Calendar } from './ui/calendar';
import {
  Calendar as CalendarIcon,
  Plus,
  Clock,
  Users,
  CheckCircle2,
  XCircle,
  ArrowDownNarrowWide,
  ArrowUpNarrowWide,
} from 'lucide-react';
import { isSameDay, startOfDay } from 'date-fns';
import { statusClass, statusLabel } from '../lib/sessionStatus';
import { t } from 'i18next';
import { useTranslation } from 'react-i18next';
import type { GameSession, PlayGroup } from '../lib/types';
import { formatDate } from '@/i18n/dates';

// Priority: final_date → fixed_date → min(poll_options.date) → null
export const getSessionDate = (session: GameSession) => {
  if (session.final_date) return new Date(session.final_date);
  if (session.fixed_date) return new Date(session.fixed_date);
  const opts = session.date_poll?.options;
  if (opts && opts.length > 0) {
    const times = opts.map(o => new Date(o.date).getTime());
    return new Date(Math.min(...times));
  }
  return null;
};

const romeDayKey = (d: Date) =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Rome' }).format(d);

export const isSessionPast = (session: GameSession) => {
  const d = getSessionDate(session);
  if (!d) return true;
  return romeDayKey(d) < romeDayKey(new Date());
};

export const SessionCard = ({ session, groups, index }: { session: GameSession; groups: PlayGroup[]; index: number }) => {
  const group = groups.find(g => g.id === session.play_group_id);

  const acceptedCount = session.participants.filter(p => p.status === 'accepted').length;
  const pendingCount = session.participants.filter(p => p.status === 'pending').length;
  const declinedCount = session.participants.filter(p => p.status === 'declined').length;

  const effectiveDate = getSessionDate(session);
  const isFinal = !!session.final_date;
  const isFixed = !session.final_date && !!session.fixed_date;

  return (
    <Link to={`/sessions/${session.id}`}>
      <Card
        className="bg-card border-border card-hover cursor-pointer h-full"
        style={{ animationDelay: `${index * 50}ms` }}
      >
        <CardHeader>
          <Badge variant="outline" className={`${statusClass(session.status)} border self-start`}>
            {statusLabel(session.status)}
          </Badge>
          <CardTitle className="text-xl mt-3">{session.summary || group?.name || t('session.fallbackTitle')}</CardTitle>
          <CardDescription className="mt-2">
            {effectiveDate ? (
              <div className="flex items-center gap-2 flex-wrap">
                <Clock className="h-4 w-4 text-primary shrink-0" />
                <span className="text-base font-semibold text-foreground">
                  {formatDate(effectiveDate, 'full')}
                </span>
                {!isFinal && isFixed && <span className="text-xs text-muted-foreground">{t('session.proposedDate')}</span>}
                {!isFinal && !isFixed && <span className="text-xs text-muted-foreground">{t('session.tentativeDate')}</span>}
              </div>
            ) : (
              <span className="italic">{t('session.dateTbd')}</span>
            )}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center gap-4 text-sm">
            <span className="flex items-center gap-1 text-green-400">
              <CheckCircle2 className="h-4 w-4" />
              {acceptedCount}
            </span>
            {pendingCount > 0 && (
              <span className="flex items-center gap-1 text-yellow-400">
                <Clock className="h-4 w-4" />
                {pendingCount}
              </span>
            )}
            {declinedCount > 0 && (
              <span className="flex items-center gap-1 text-red-400">
                <XCircle className="h-4 w-4" />
                {declinedCount}
              </span>
            )}
            <span className="flex items-center gap-1 text-muted-foreground ml-auto">
              <Users className="h-4 w-4" />
              {session.participants.length}
            </span>
          </div>
        </CardContent>
      </Card>
    </Link>
  );
};

const EmptyState = ({ title, description, createHref }: { title: string; description: string; createHref: string }) => (
  <Card className="bg-card border-border">
    <CardContent className="flex flex-col items-center justify-center py-16">
      <CalendarIcon className="h-16 w-16 text-muted-foreground mb-4" />
      <h3 className="text-xl font-semibold text-foreground mb-2">{title}</h3>
      <p className="text-muted-foreground text-center max-w-md mb-6">{description}</p>
      <Link to={createHref}>
        <Button className="rounded-full" data-testid="empty-create-btn">
          <Plus className="h-4 w-4 mr-2" /> {t('session.createSession')}
        </Button>
      </Link>
    </CardContent>
  </Card>
);

export const SessionsCalendarView = ({
  sessions,
  groups,
  emptyTitle = t('session.noSessions'),
  emptyDescription = t('session.noSessionsHint'),
  createHref = '/sessions/create',
}: {
  sessions: GameSession[];
  groups: PlayGroup[];
  emptyTitle?: string;
  emptyDescription?: string;
  createHref?: string;
}) => {
  useTranslation(); // shows the new language as soon as it changes
  const [selectedDay, setSelectedDay] = useState<Date | null>(null);
  const [sortDir, setSortDir] = useState('desc');

  const sessionCountByDay = useMemo(() => {
    const m = new Map();
    for (const s of sessions) {
      const d = getSessionDate(s);
      if (!d) continue;
      const key = startOfDay(d).getTime();
      m.set(key, (m.get(key) ?? 0) + 1);
    }
    return m;
  }, [sessions]);

  const visibleSessions = useMemo(() => {
    const filtered = selectedDay
      ? sessions.filter(s => {
          const d = getSessionDate(s);
          return d && isSameDay(d, selectedDay);
        })
      : [...sessions];

    const dir = sortDir === 'desc' ? -1 : 1;
    return filtered.sort((a, b) => {
      const da = getSessionDate(a);
      const db = getSessionDate(b);
      if (da && db) return (da.getTime() - db.getTime()) * dir;
      if (da && !db) return -1;
      if (!da && db) return 1;
      return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
    });
  }, [sessions, selectedDay, sortDir]);

  if (sessions.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} createHref={createHref} />;
  }

  const daysWithSessions = Array.from(sessionCountByDay.keys()).map(t => new Date(t));
  // Open on the month containing the first selectable day (earliest session);
  // fall back to today when there are no dated sessions.
  const calendarDefaultMonth = daysWithSessions.length > 0
    ? daysWithSessions.reduce((min, d) => (d < min ? d : min), daysWithSessions[0])
    : new Date();

  return (
    <div className="space-y-6">
      <Card className="bg-card border-border">
        <CardContent className="p-4 space-y-3">
          <Calendar
            defaultMonth={calendarDefaultMonth}
            modifiers={{
              hasSession: daysWithSessions,
              selectedDay: selectedDay ? [selectedDay] : [],
            }}
            modifiersClassNames={{
              hasSession: 'rounded-md ring-2 ring-inset ring-primary/60 font-bold text-primary cursor-pointer hover:ring-primary hover:bg-primary/10',
              selectedDay: 'rounded-md !bg-primary !text-primary-foreground font-bold cursor-pointer hover:!bg-primary/90',
            }}
            disabled={(d) => !sessionCountByDay.has(startOfDay(d).getTime())}
            onDayClick={(d) => {
              setSelectedDay((prev) => (prev && isSameDay(prev, d) ? null : d));
            }}
            components={{
              DayContent: ({ date }) => {
                const count = sessionCountByDay.get(startOfDay(date).getTime()) ?? 0;
                return (
                  <span className="relative inline-flex items-center justify-center w-full h-full">
                    {date.getDate()}
                    {count > 1 && (
                      <span className="absolute -top-1 -right-1 h-4 min-w-[1rem] px-1 rounded-full bg-primary ring-2 ring-background text-[10px] leading-4 text-primary-foreground font-semibold">
                        {count}
                      </span>
                    )}
                  </span>
                );
              },
            }}
            classNames={{
              months: 'flex flex-col w-full',
              month: 'w-full space-y-3',
              caption: 'flex justify-center pt-1 relative items-center',
              caption_label: 'text-sm font-medium',
              table: 'w-full border-collapse',
              head_row: 'flex w-full',
              head_cell: 'flex-1 text-muted-foreground font-normal text-[0.8rem] text-center rounded-md',
              row: 'flex w-full mt-1',
              cell: 'flex-1 relative p-0 text-center text-sm focus-within:relative focus-within:z-20',
              day: 'w-full h-9 p-0 font-normal rounded-md transition-colors hover:bg-accent hover:text-accent-foreground aria-selected:opacity-100 focus-visible:outline-none',
              day_today: 'bg-accent text-accent-foreground',
              day_disabled: 'text-muted-foreground opacity-30 cursor-not-allowed hover:bg-transparent hover:text-muted-foreground',
              day_outside: 'text-muted-foreground opacity-40',
            }}
          />

          <div className="flex flex-wrap gap-3 text-xs text-muted-foreground px-1">
            <span className="flex items-center gap-1.5">
              <span className="inline-block h-3 w-3 rounded-sm ring-2 ring-inset ring-primary/60" />
              {t('session.legendHasSessions')}
            </span>
            <span className="flex items-center gap-1.5">
              <span className="inline-block h-3 w-3 rounded-sm bg-primary" />
              {t('session.legendSelected')}
            </span>
          </div>
        </CardContent>
      </Card>

      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div className="flex items-center gap-2">
          <p className="text-sm text-muted-foreground">
            {selectedDay
              ? t('session.onDay', { date: formatDate(selectedDay, 'long'), count: visibleSessions.length })
              : t('session.all', { count: visibleSessions.length })}
          </p>
          {selectedDay && (
            <Button variant="ghost" size="sm" onClick={() => setSelectedDay(null)}>
              {t('session.clear')}
            </Button>
          )}
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => setSortDir(d => (d === 'desc' ? 'asc' : 'desc'))}
          className="gap-2"
          data-testid="sort-toggle"
        >
          {sortDir === 'desc'
            ? <ArrowDownNarrowWide className="h-4 w-4" />
            : <ArrowUpNarrowWide className="h-4 w-4" />}
          {sortDir === 'desc' ? t('session.newestFirst') : t('session.oldestFirst')}
        </Button>
      </div>

      {visibleSessions.length === 0 ? (
        <div className="text-center py-8 text-muted-foreground text-sm">
          {t('session.noneOnDay')}
        </div>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {visibleSessions.map((session, index) => (
            <SessionCard key={session.id} session={session} groups={groups} index={index} />
          ))}
        </div>
      )}
    </div>
  );
};

export default SessionsCalendarView;
