import { createContext, useContext, useState, useEffect, useCallback, useRef, type ReactNode } from 'react';
import { t } from 'i18next';
import axios, { type AxiosInstance } from 'axios';
import { toast } from 'sonner';
import { signOutGoogleNative } from '../helpers/googleAuth';
import {
  API_URL,
  CSRF_HEADER_VALUE,
  clearStoredToken,
  createApiClient,
  getStoredToken,
  storeToken,
} from '../lib/api';
import { queryClient } from '../lib/queryClient';
import type { User } from '../lib/types';

export { CSRF_HEADER_VALUE };

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  login: (identifier: string, password: string) => Promise<User>;
  loginViaCookie: () => Promise<User>;
  loginViaGoogleMobile: (credentials: { idToken: string; serverAuthCode?: string | null }) => Promise<User>;
  register: (email: string, password: string, nickname: string) => Promise<{ message?: string }>;
  resendVerification: (email: string) => Promise<string>;
  deleteAccount: (confirmNickname: string, deleteGoogleCalendar: boolean) => Promise<void>;
  logoutAll: () => Promise<void>;
  logout: () => Promise<void>;
  updateUser: (userData: User | null) => void;
  api: () => AxiosInstance;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(getStoredToken());
  const [loading, setLoading] = useState(true);

  // Kept in a ref for the 401 handler of the client, which is created once
  const userRef = useRef<User | null>(null);
  useEffect(() => {
    userRef.current = user;
  }, [user]);

  // The one client of the app (F5-01, src/lib/api.js). A 401 while signed in
  // means the session expired or was revoked (F5-10): end it here too, so the
  // protected pages send the user to the login instead of showing errors.
  // A 401 while signed out (a wrong password) is just the answer to show.
  const clientRef = useRef<AxiosInstance | null>(null);
  if (clientRef.current === null) {
    clientRef.current = createApiClient({
      onUnauthorized: () => {
        if (!userRef.current) return;
        userRef.current = null;
        clearStoredToken();
        queryClient.clear(); // nobody else must see the data of this session
        setToken(null);
        setUser(null);
        toast.info(t('auth.sessionEnded'));
      },
    });
  }
  // Pages call api().get(...): the same client every time (F5-01)
  const api = useCallback(() => clientRef.current as AxiosInstance, []);

  useEffect(() => {
    // Always attempt /auth/me on mount: the user may be authenticated via the
    // HttpOnly cookie set by the Google OAuth flow, even if there is no token
    // in localStorage.
    const initAuth = async () => {
      try {
        const response = await api().get('/auth/me');
        setUser(response.data);
        // F5-10: renew the session at every start, so who uses the app never
        // has to log in again (it lasts SESSION_DAYS from the last start).
        // The web session is the HttpOnly cookie, renewed by the backend. A
        // token in storage is renewed (Android), or, when the backend answers
        // with the cookie and no token, it has moved there (a page logged in
        // before F5-10): the stored one is dropped.
        try {
          const renewed = await api().post('/auth/refresh');
          if (token) {
            const renewedToken = renewed.data?.access_token;
            if (renewedToken) {
              storeToken(renewedToken);
              setToken(renewedToken);
            } else {
              clearStoredToken();
              setToken(null);
            }
          }
        } catch {
          // the current session is still valid: renew at the next start
        }
      } catch {
        if (token) {
          clearStoredToken();
          setToken(null);
        }
        setUser(null);
      } finally {
        setLoading(false);
      }
    };
    initAuth();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = async (identifier: string, password: string) => {
    const response = await api().post('/auth/login', { identifier, password });
    const { access_token, user: userData } = response.data;
    // no token on the web: the session is the cookie the backend just set
    if (access_token) {
      storeToken(access_token);
      setToken(access_token);
    }
    setUser(userData);
    return userData;
  };

  // Used by the Google OAuth callback page. The backend has already set an
  // HttpOnly auth cookie before redirecting here, so we just read the profile
  // with credentials attached — no token ever touches JavaScript.
  const loginViaCookie = async () => {
    const response = await axios.get(`${API_URL}/auth/me`, { withCredentials: true });
    setUser(response.data);
    return response.data;
  };

  // Always answers with the same message (the backend does not reveal whether
  // the account exists); the caller shows it.
  const resendVerification = async (email: string) => {
    const response = await api().post('/auth/resend-verification', { email });
    return response.data.message;
  };

  // Used by the native Android flow (Capacitor Google Sign-In). The native
  // plugin returned an id_token (identity) and optionally a serverAuthCode
  // (that the backend will exchange for a refresh_token to enable Google
  // Calendar offline access). We post both to the backend which verifies the
  // id_token, optionally swaps the code, and returns a bearer token in the
  // response body (same pattern as email/password login). No cookie involved.
  const loginViaGoogleMobile = async ({ idToken, serverAuthCode }: { idToken: string; serverAuthCode?: string | null }) => {
    const response = await axios.post(`${API_URL}/auth/google/mobile`, {
      id_token: idToken,
      server_auth_code: serverAuthCode || null,
    });
    const { access_token, user: userData } = response.data;
    storeToken(access_token);
    setToken(access_token);
    setUser(userData);
    return userData;
  };

  // Registration does not log the user in: the backend only answers
  // {message} and the account must be verified via email first. Token and
  // user state are left untouched (writing `undefined` here used to store the
  // string "undefined" as token and send "Bearer undefined" on every call).
  const register = async (email: string, password: string, nickname: string) => {
    const response = await api().post('/auth/register', {
      email,
      password,
      nickname,
    });
    return response.data;
  };

  const logout = async () => {
    clearStoredToken();
    queryClient.clear(); // the next user must not see this one's data
    setToken(null);
    setUser(null);
    // Fire-and-forget: the backend clears the HttpOnly cookie. Failures here
    // only mean the cookie lingers until its natural expiry — not a blocker.
    try {
      await axios.post(`${API_URL}/auth/logout`, {}, { withCredentials: true });
    } catch {
      // ignore
    }
    // On Android, also revoke the cached Google Sign-In session so that the
    // next "Continue with Google" tap shows the account chooser again
    // instead of silently signing in with the previously chosen account.
    // No-op on the web (the helper checks Capacitor.isNativePlatform()).
    await signOutGoogleNative();
  };

  // DELETE /users/me (F6-06): the backend deletes everything and clears the
  // cookie; here the local session goes too.
  const deleteAccount = async (confirmNickname: string, deleteGoogleCalendar: boolean) => {
    await api().delete('/users/me', {
      data: { confirm_nickname: confirmNickname, delete_google_calendar: deleteGoogleCalendar },
    });
    await logout();
  };

  // "Sign out of all devices" (F5-10): every token of the user stops working,
  // this one included; then the local session goes too.
  const logoutAll = async () => {
    await api().post('/auth/logout-all');
    await logout();
  };

  const updateUser = (userData: User | null) => {
    setUser(userData);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, loginViaCookie, loginViaGoogleMobile, register, resendVerification, deleteAccount, logoutAll, logout, updateUser, api }}>
      {children}
    </AuthContext.Provider>
  );
};
