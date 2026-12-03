// serverClientId for the GoogleAuth plugin = Google OAuth Web Client ID
// (NOT the Android Client ID). Injected by the CI at build time via env var.
// Locally: export REACT_APP_GOOGLE_CLIENT_ID_WEB=... before `npx cap sync`.
const googleWebClientId = process.env.REACT_APP_GOOGLE_CLIENT_ID_WEB || '';

module.exports = {
  appId: 'com.boardgame.hub',
  appName: 'Boardgame Hub',
  webDir: 'build',
  server: {
    androidScheme: 'https',
  },
  plugins: {
    GoogleAuth: {
      // Scopes requested from the user at the first native login. The
      // calendar.app.created scope enables the same Google Calendar
      // functionality as the existing web flow: create/manage only the
      // dedicated "BoardGame Hub" calendar, with no access to others.
      scopes: [
        'profile',
        'email',
        'https://www.googleapis.com/auth/calendar.app.created',
      ],
      serverClientId: googleWebClientId,
      // false (F5-10): true made Google show the consent screen at every
      // sign-in. The plugin still returns a serverAuthCode; Google adds a
      // refresh_token to it the first time (when it asks for consent anyway),
      // and the backend keeps the one it has when a later code brings none.
      // Who lost it reconnects Google Calendar from the settings.
      forceCodeForRefreshToken: false,
    },
  },
};
