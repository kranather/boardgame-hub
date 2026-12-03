import { render, screen } from '@testing-library/react';
import { Trans } from 'react-i18next';

// The texts with a link or a name in them are one translation with tags, so
// that the words can change order in another language.
test('a text with a link keeps the link in the right words', () => {
  render(<Trans i18nKey="auth.privacyNotice" components={{ policy: <a href="/privacy.html" /> }} />);
  expect(screen.getByRole('link', { name: 'Privacy policy' }).getAttribute('href')).toBe('/privacy.html');
});

test('a text with a value shows the value inside its tag', () => {
  render(<Trans i18nKey="auth.verificationSent" values={{ email: 'a@b.c' }} components={{ strong: <b /> }} />);
  expect(screen.getByText('a@b.c').tagName).toBe('B');
});
