import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { signOutGoogleNative } from '../helpers/googleAuth';

// Value the backend expects in X-Requested-With (helper_user_service.py)
export const CSRF_HEADER_VALUE = 'BoardGameHub';
const API_URL = `${process.env.REACT_APP_BACKEND_URL}/api`;

const AuthContext = createContext(null);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('token'));
  const [loading, setLoading] = useState(true);

  const api = useCallback(() => {
    const instance = axios.create({
      baseURL: API_URL,
      withCredentials: true,
      headers: {
        // CSRF (F4-04): the backend requires it on writes authenticated by the cookie
        'X-Requested-With': CSRF_HEADER_VALUE,
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });
    return instance;
  }, [token]);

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
        // A cookie login (Google on the web) gets a new cookie from the
        // backend; the token of the body is kept only where one was stored.
        try {
          const renewed = await api().post('/auth/refresh');
          if (token && renewed.data?.access_token) {
            localStorage.setItem('token', renewed.data.access_token);
            setToken(renewed.data.access_token);
          }
        } catch (_) {
          // the current session is still valid: renew at the next start
        }
      } catch (error) {
        if (token) {
          localStorage.removeItem('token');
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

  const login = async (identifier, password) => {
    const response = await api().post('/auth/login', { identifier, password });
    const { access_token, user: userData } = response.data;
    localStorage.setItem('token', access_token);
    setToken(access_token);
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
  const resendVerification = async (email) => {
    const response = await api().post('/auth/resend-verification', { email });
    return response.data.message;
  };

  // Used by the native Android flow (Capacitor Google Sign-In). The native
  // plugin returned an id_token (identity) and optionally a serverAuthCode
  // (that the backend will exchange for a refresh_token to enable Google
  // Calendar offline access). We post both to the backend which verifies the
  // id_token, optionally swaps the code, and returns a bearer token in the
  // response body (same pattern as email/password login). No cookie involved.
  const loginViaGoogleMobile = async ({ idToken, serverAuthCode }) => {
    const response = await axios.post(`${API_URL}/auth/google/mobile`, {
      id_token: idToken,
      server_auth_code: serverAuthCode || null,
    });
    const { access_token, user: userData } = response.data;
    localStorage.setItem('token', access_token);
    setToken(access_token);
    setUser(userData);
    return userData;
  };

  // Registration does not log the user in: the backend only answers
  // {message} and the account must be verified via email first. Token and
  // user state are left untouched (writing `undefined` here used to store the
  // string "undefined" as token and send "Bearer undefined" on every call).
  const register = async (email, password, nickname) => {
    const response = await api().post('/auth/register', {
      email,
      password,
      nickname,
    });
    return response.data;
  };

  const logout = async () => {
    localStorage.removeItem('token');
    setToken(null);
    setUser(null);
    // Fire-and-forget: the backend clears the HttpOnly cookie. Failures here
    // only mean the cookie lingers until its natural expiry — not a blocker.
    try {
      await axios.post(`${API_URL}/auth/logout`, {}, { withCredentials: true });
    } catch (_) {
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
  const deleteAccount = async (confirmNickname, deleteGoogleCalendar) => {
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

  const updateUser = (userData) => {
    setUser(userData);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, loginViaCookie, loginViaGoogleMobile, register, resendVerification, deleteAccount, logoutAll, logout, updateUser, api }}>
      {children}
    </AuthContext.Provider>
  );
};
