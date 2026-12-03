import i18n from './index';
import english from './locales/en.json';
import italian from './locales/it.json';

// the keys of a nested object, as "a.b.c"
const keysOf = (tree: Record<string, unknown>, prefix = ''): string[] =>
  Object.entries(tree).flatMap(([key, value]) =>
    typeof value === 'object' && value !== null
      ? keysOf(value as Record<string, unknown>, `${prefix}${key}.`)
      : [`${prefix}${key}`]
  );

const placeholders = (text: string) => (text.match(/{{\s*\w+\s*}}/g) ?? []).sort();
const textOf = (tree: Record<string, unknown>, key: string) =>
  key.split('.').reduce<unknown>((node, part) => (node as Record<string, unknown>)[part], tree) as string;

describe('translations', () => {
  it('runs in English in the tests', () => {
    expect(i18n.resolvedLanguage).toBe('en');
    expect(i18n.t('nav.groups')).toBe('Groups');
  });

  it('has no key in Italian that English lacks (a stray key is a typo)', () => {
    const englishKeys = new Set(keysOf(english));
    expect(keysOf(italian).filter((key) => !englishKeys.has(key))).toEqual([]);
  });

  it('keeps the same {{placeholders}} as English in every text it translates', () => {
    const wrong = keysOf(italian).filter((key) => {
      return placeholders(textOf(italian, key)).join() !== placeholders(textOf(english, key)).join();
    });
    expect(wrong).toEqual([]);
  });

  it('shows a text that a language lacks in English', async () => {
    i18n.addResource('en', 'translation', 'test.onlyEnglish', 'English text');
    await i18n.changeLanguage('it');
    expect(i18n.t('test.onlyEnglish' as never)).toBe('English text');
    await i18n.changeLanguage('en');
  });
});
