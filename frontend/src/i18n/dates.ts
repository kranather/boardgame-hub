// Dates in the language of the app (F6-04). The shapes are named, because the
// order of day and month changes with the language: "Monday, March 3, 2030"
// and "lunedì 3 marzo 2030". The patterns are in the translation files
// (`dateFormats`); the names of days and months come from the date-fns locale.
import { format, type Locale } from 'date-fns';
import { enUS, it } from 'date-fns/locale';
import i18n from './index';

const LOCALES: Record<string, Locale> = { en: enUS, it };

export const dateLocale = (): Locale => LOCALES[i18n.resolvedLanguage ?? 'en'] ?? enUS;

type NamedFormat = 'full' | 'long' | 'medium' | 'dayShort' | 'dayShortYear';
// date-fns localized shapes: they follow the locale by themselves
type LocaleFormat = 'PPP' | 'PPpp';

export const formatDate = (date: Date | number, shape: NamedFormat | LocaleFormat): string => {
  const pattern = shape === 'PPP' || shape === 'PPpp' ? shape : i18n.t(`dateFormats.${shape}`);
  return format(date, pattern, { locale: dateLocale() });
};
