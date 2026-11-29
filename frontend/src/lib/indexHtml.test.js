import fs from 'fs';
import path from 'path';

const indexHtml = fs.readFileSync(path.join(__dirname, '..', '..', 'public', 'index.html'), 'utf8');

// In the Android app (Capacitor) the page origin is https://localhost: Google
// profile pictures answer 403 to a request with that Referer, so the avatar
// was broken in the APK and fine on the web.
test('the app sends no Referer, so Google profile pictures load in the Android app', () => {
  expect(indexHtml).toMatch(/<meta name="referrer" content="no-referrer"\s*\/?>/);
});
