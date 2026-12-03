// Translations of the app (F6-04). English is the reference: it is the
// fallback of every other language, the keys are typed from en.json (a
// missing key is a compile error) and the tests always run in English
// (src/setupTests.ts). Another language only has to be complete enough to be
// useful: a text it lacks shows in English.
import i18n from 'i18next';
import LanguageDetector from 'i18next-browser-languagedetector';
import { initReactI18next } from 'react-i18next';
import en from './locales/en.json';
import it from './locales/it.json';

// each language is named in itself
export const LANGUAGES = [
  { code: 'en', name: 'English' },
  { code: 'it', name: 'Italiano' },
] as const;

export const resources = {
  en: { translation: en },
  it: { translation: it },
} as const;

void i18n
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources,
    fallbackLng: 'en',
    supportedLngs: LANGUAGES.map((language) => language.code),
    // "it-IT" is Italian
    load: 'languageOnly',
    // first the choice of the user, then the language of the browser or phone
    detection: { order: ['localStorage', 'navigator'], caches: ['localStorage'], lookupLocalStorage: 'language' },
    interpolation: { escapeValue: false }, // React escapes
    initAsync: false, // the resources are in the bundle: ready at once
  });

const setDocumentLanguage = (language: string) => {
  document.documentElement.lang = language;
};
setDocumentLanguage(i18n.resolvedLanguage ?? 'en');
i18n.on('languageChanged', setDocumentLanguage);

export default i18n;
