// Loaded by Jest before every test file (Create React App convention).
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
