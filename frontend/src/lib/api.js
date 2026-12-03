// The one HTTP client of the app (F5-01). Every call goes through it:
// - base URL, cookies (withCredentials) and the CSRF header (F4-04);
// - the Bearer token, read from storage at every request, so a renewed or
//   cleared token takes effect at once;
// - a 401 while signed in (session expired or revoked, F5-10) ends the session
//   in the app, through onUnauthorized, instead of leaving pages that only
//   show errors until a reload.
import axios from 'axios';

export const API_URL = `${import.meta.env.REACT_APP_BACKEND_URL}/api`;

// Value the backend expects in X-Requested-With (helper_user_service.py)
export const CSRF_HEADER_VALUE = 'BoardGameHub';

const TOKEN_KEY = 'token';

export const getStoredToken = () => localStorage.getItem(TOKEN_KEY);
export const storeToken = (token) => localStorage.setItem(TOKEN_KEY, token);
export const clearStoredToken = () => localStorage.removeItem(TOKEN_KEY);

export const createApiClient = ({ onUnauthorized, adapter } = {}) => {
  const client = axios.create({
    baseURL: API_URL,
    withCredentials: true,
    headers: { 'X-Requested-With': CSRF_HEADER_VALUE },
    ...(adapter ? { adapter } : {}),
  });

  client.interceptors.request.use((config) => {
    const token = getStoredToken();
    if (token) {
      config.headers = { ...config.headers, Authorization: `Bearer ${token}` };
    }
    return config;
  });

  client.interceptors.response.use(
    (response) => response,
    (error) => {
      if (error?.response?.status === 401 && onUnauthorized) {
        onUnauthorized(error);
      }
      return Promise.reject(error);
    }
  );

  return client;
};

// "Value error, nickname too short" -> "nickname too short"
const cleanValidationMessage = (msg) => String(msg).replace(/^Value error, /, '');

/**
 * A message to show for a failed call. FastAPI's `detail` is a string for the
 * errors raised by the app, but a list of objects for a 422 (request
 * validation): toasting it as it is showed "[object Object]".
 */
export const errorMessage = (error, fallback) => {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string' && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((item) => {
        if (!item || typeof item !== 'object') return String(item);
        const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
        const msg = cleanValidationMessage(item.msg ?? 'invalid value');
        return field && field !== 'body' ? `${field}: ${msg}` : msg;
      })
      .join('; ');
  }
  if (error?.request && !error?.response) {
    return 'The server cannot be reached. Check your connection and try again.';
  }
  return fallback;
};
