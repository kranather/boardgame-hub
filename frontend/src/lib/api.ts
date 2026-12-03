// The one HTTP client of the app (F5-01). Every call goes through it:
// - base URL, cookies (withCredentials) and the CSRF header (F4-04);
// - the Bearer token (Android only, and a web page that still holds one from
//   before F5-10), read from storage at every request, so a renewed or
//   cleared token takes effect at once; on the web the session is the cookie;
// - a 401 while signed in (session expired or revoked, F5-10) ends the session
//   in the app, through onUnauthorized, instead of leaving pages that only
//   show errors until a reload.
import { t } from 'i18next';
import axios, { type AxiosAdapter, type AxiosError } from 'axios';
import { Capacitor } from '@capacitor/core';
import type { HttpError } from './types';

export const API_URL = `${import.meta.env.REACT_APP_BACKEND_URL}/api`;

// Value the backend expects in X-Requested-With (helper_user_service.py)
export const CSRF_HEADER_VALUE = 'BoardGameHub';

// Where the session lives (F5-10). On the web it is the HttpOnly cookie: the
// backend sets it at login and renewal when this header asks for it, and the
// token never reaches JavaScript. The Android app has no cookie it can trust
// and keeps the token in storage, sent as a Bearer.
export const AUTH_MODE_HEADER = 'X-Auth-Mode';
export const usesCookieSession = () => !Capacitor.isNativePlatform();

const TOKEN_KEY = 'token';

export const getStoredToken = () => localStorage.getItem(TOKEN_KEY);
export const storeToken = (token: string) => localStorage.setItem(TOKEN_KEY, token);
export const clearStoredToken = () => localStorage.removeItem(TOKEN_KEY);

interface ApiClientOptions {
  onUnauthorized?: (error: AxiosError) => void;
  adapter?: AxiosAdapter;
}

export const createApiClient = ({ onUnauthorized, adapter }: ApiClientOptions = {}) => {
  const client = axios.create({
    baseURL: API_URL,
    withCredentials: true,
    headers: {
      'X-Requested-With': CSRF_HEADER_VALUE,
      ...(usesCookieSession() ? { [AUTH_MODE_HEADER]: 'cookie' } : {}),
    },
    ...(adapter ? { adapter } : {}),
  });

  client.interceptors.request.use((config) => {
    const token = getStoredToken();
    if (token) {
      config.headers.set('Authorization', `Bearer ${token}`);
    }
    return config;
  });

  client.interceptors.response.use(
    (response) => response,
    (error: AxiosError) => {
      if (error?.response?.status === 401 && onUnauthorized) {
        onUnauthorized(error);
      }
      return Promise.reject(error);
    }
  );

  return client;
};

// "Value error, nickname too short" -> "nickname too short"
const cleanValidationMessage = (msg: unknown) => String(msg).replace(/^Value error, /, '');

/**
 * A message to show for a failed call. FastAPI's `detail` is a string for the
 * errors raised by the app, but a list of objects for a 422 (request
 * validation): toasting it as it is showed "[object Object]".
 */
export const errorMessage = (error: unknown, fallback: string) => {
  const failure = error as HttpError | null | undefined;
  const detail = failure?.response?.data?.detail;
  if (typeof detail === 'string' && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((item: { loc?: unknown[]; msg?: unknown } | null) => {
        if (!item || typeof item !== 'object') return String(item);
        const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
        const msg = cleanValidationMessage(item.msg ?? t('errors.invalidValue'));
        return field && field !== 'body' ? `${field}: ${msg}` : msg;
      })
      .join('; ');
  }
  if (failure?.request && !failure?.response) {
    return t('errors.unreachable');
  }
  return fallback;
};
