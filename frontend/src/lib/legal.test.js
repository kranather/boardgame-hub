import fs from 'fs';
import path from 'path';
import { PRIVACY_POLICY_URL } from './legal';

const page = fs.readFileSync(
  path.join(__dirname, '..', '..', 'public', PRIVACY_POLICY_URL.replace(/^\//, '')),
  'utf8',
);

test('the privacy page exists in public/ with both languages', () => {
  expect(page).toContain('<section id="it" lang="it">');
  expect(page).toContain('<section id="en" lang="en">');
  expect(page).toContain('support@kranather.eu');
});

test('the privacy page loads nothing from third parties', () => {
  expect(page).not.toMatch(/<script/i);
  expect(page).not.toMatch(/(src|href)="(https?:)?\/\/(?!developers\.google\.com|myaccount\.google\.com|www\.garanteprivacy\.it)/i);
  expect(page).not.toMatch(/@import|fonts\.googleapis/i);
});
