// The keys of t() come from the English file: a key that does not exist, or
// a typo in one, does not compile.
import 'i18next';
import type en from './locales/en.json';

declare module 'i18next' {
  interface CustomTypeOptions {
    defaultNS: 'translation';
    resources: { translation: typeof en };
  }
}
