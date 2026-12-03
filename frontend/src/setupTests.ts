// Loaded by Vitest before every test file.
// Matchers like toBeInTheDocument / toBeDisabled (F5-11).
import '@testing-library/jest-dom';

// jsdom has none of these; the Radix components (radio group, checkbox,
// select) use them.
if (!global.ResizeObserver) {
  global.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}
if (!Element.prototype.scrollIntoView) {
  Element.prototype.scrollIntoView = () => {};
}
if (!Element.prototype.hasPointerCapture) {
  Element.prototype.hasPointerCapture = () => false;
  Element.prototype.releasePointerCapture = () => {};
}

// The tests run in English, whatever the language of the machine: English is
// the reference language of the app (F6-04). A test that changes the language
// starts the next one in English again.
import i18n from '@/i18n';

beforeEach(async () => {
  await i18n.changeLanguage('en');
});
