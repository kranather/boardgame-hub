// Date and time helpers of the session creation wizard (F5-03).
import i18n from '@/i18n';
export const getRemainingCurrentWeek = () => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const dow = today.getDay(); // 0=Sun..6=Sat
  const daysUntilSunday = dow === 0 ? 0 : 7 - dow;
  return Array.from({ length: daysUntilSunday + 1 }, (_, i) => {
    const d = new Date(today);
    d.setDate(today.getDate() + i);
    return d;
  });
};

export const getNextWeek = () => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const dow = today.getDay();
  const daysUntilNextMonday = dow === 0 ? 1 : 8 - dow;
  const monday = new Date(today);
  monday.setDate(today.getDate() + daysUntilNextMonday);
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(monday);
    d.setDate(monday.getDate() + i);
    return d;
  });
};


type WeekDay = 0 | 1 | 2 | 3 | 4 | 5 | 6;

const getWeekStartsOn = (): WeekDay => {
  try {
    const firstDay = (new Intl.Locale(navigator.language) as Intl.Locale & { weekInfo?: { firstDay: number } }).weekInfo?.firstDay ?? 1;
    return (firstDay === 7 ? 0 : firstDay) as WeekDay;
  } catch {
    return 1;
  }
};
export const WEEK_STARTS_ON = getWeekStartsOn();

export const formatTime = (timeStr: string | null | undefined) => {
  if (!timeStr) return '';
  try {
    const [h, m] = timeStr.split(':').map(Number);
    const d = new Date();
    d.setHours(h, m, 0, 0);
    return new Intl.DateTimeFormat(i18n.resolvedLanguage ?? navigator.language, { hour: 'numeric', minute: '2-digit' }).format(d);
  } catch {
    return timeStr;
  }
};
