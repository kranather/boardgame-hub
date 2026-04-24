import { Capacitor } from '@capacitor/core';

// The plugin is dynamically imported so it only loads on native platforms.
// On the web we keep the classic backend OAuth redirect
// (/api/auth/google/login). A static import would cause runtime errors
// when the plugin tries to reach native code that isn't available in the
// browser.

let googleAuthPluginPromise = null;

const loadPlugin = async () => {
  if (!googleAuthPluginPromise) {
    googleAuthPluginPromise = import('@codetrix-studio/capacitor-google-auth').then(
      (mod) => mod.GoogleAuth,
    );
  }
  return googleAuthPluginPromise;
};

export const isNativeApp = () => Capacitor.isNativePlatform();

// Scopes requested from the user at native sign-in. Kept aligned with
// capacitor.config.js and the backend scopes (app.config.GOOGLE_SCOPES).
const NATIVE_SCOPES = [
  'profile',
  'email',
  'https://www.googleapis.com/auth/calendar.app.created',
];

export const initializeNativeGoogleAuth = async () => {
  if (!isNativeApp()) return;
  const serverClientId = process.env.REACT_APP_GOOGLE_CLIENT_ID_WEB;
  if (!serverClientId) {
    // eslint-disable-next-line no-console
    console.warn('[GoogleAuth] REACT_APP_GOOGLE_CLIENT_ID_WEB not set: mobile Google Sign-In will not work.');
    return;
  }
  const GoogleAuth = await loadPlugin();
  await GoogleAuth.initialize({
    clientId: serverClientId,
    scopes: NATIVE_SCOPES,
    // true => the plugin returns a serverAuthCode in addition to the
    // access_token. Required because the backend will exchange the code
    // for a refresh_token (Calendar offline access).
    grantOfflineAccess: true,
  });
};

// Returns { idToken, serverAuthCode } or throws.
// idToken        -> JWT that identifies the user (always present)
// serverAuthCode -> authorization code that the backend exchanges for
//                   access_token + refresh_token from Google. Present
//                   when forceCodeForRefreshToken + grantOfflineAccess
//                   are enabled.
export const signInWithGoogleNative = async () => {
  const GoogleAuth = await loadPlugin();
  const result = await GoogleAuth.signIn();
  const idToken = result?.authentication?.idToken;
  if (!idToken) {
    throw new Error('Google Sign-In did not return an id_token');
  }
  return {
    idToken,
    serverAuthCode: result?.serverAuthCode || null,
  };
};

export const signOutGoogleNative = async () => {
  if (!isNativeApp()) return;
  try {
    const GoogleAuth = await loadPlugin();
    await GoogleAuth.signOut();
  } catch {
    // non-blocking
  }
};
