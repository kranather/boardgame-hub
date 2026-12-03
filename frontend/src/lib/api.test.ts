import { Capacitor } from '@capacitor/core';
import type { InternalAxiosRequestConfig } from 'axios';
import { clearStoredToken, createApiClient, errorMessage, storeToken } from './api';

// An adapter that answers every request with `status` and records the config.
const fakeAdapter = (status: number, seen: InternalAxiosRequestConfig[]) => async (config: InternalAxiosRequestConfig) => {
  seen.push(config);
  const response = { status, statusText: String(status), data: { ok: true }, headers: {}, config };
  if (status >= 400) {
    const error = new Error(`HTTP ${status}`) as Error & { config?: unknown; response?: unknown };
    error.config = config;
    error.response = response;
    throw error;
  }
  return response;
};

describe('createApiClient', () => {
  afterEach(() => clearStoredToken());

  it('sends the CSRF header and the stored token, read at every request', async () => {
    const seen: InternalAxiosRequestConfig[] = [];
    const client = createApiClient({ adapter: fakeAdapter(200, seen) });

    await client.get('/a');
    storeToken('t1');
    await client.get('/b');

    expect(seen[0].headers['X-Requested-With']).toBe('BoardGameHub');
    expect(seen[0].headers.Authorization).toBeUndefined();
    expect(seen[1].headers.Authorization).toBe('Bearer t1');
    expect(seen[1].withCredentials).toBe(true);
  });

  it('asks for the session in the cookie on the web, and not in the app (F5-10)', async () => {
    const seen: InternalAxiosRequestConfig[] = [];
    await createApiClient({ adapter: fakeAdapter(200, seen) }).get('/a');
    expect(seen[0].headers['X-Auth-Mode']).toBe('cookie');

    const native = vi.spyOn(Capacitor, 'isNativePlatform').mockReturnValue(true);
    try {
      await createApiClient({ adapter: fakeAdapter(200, seen) }).get('/b');
      expect(seen[1].headers['X-Auth-Mode']).toBeUndefined();
    } finally {
      native.mockRestore();
    }
  });

  it('calls onUnauthorized on a 401, and still rejects', async () => {
    const onUnauthorized = vi.fn();
    const client = createApiClient({ onUnauthorized, adapter: fakeAdapter(401, []) });

    await expect(client.get('/me')).rejects.toBeDefined();
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it('does not call it for other errors', async () => {
    const onUnauthorized = vi.fn();
    const client = createApiClient({ onUnauthorized, adapter: fakeAdapter(403, []) });

    await expect(client.get('/x')).rejects.toBeDefined();
    expect(onUnauthorized).not.toHaveBeenCalled();
  });
});

describe('errorMessage', () => {
  const failed = (detail: unknown) => ({ response: { data: { detail } } });

  it('shows the message of the backend', () => {
    expect(errorMessage(failed('Group not found'), 'x')).toBe('Group not found');
  });

  it('turns a 422 list into readable text, with the field', () => {
    const detail = [
      { type: 'value_error', loc: ['body', 'email'], msg: 'value is not a valid email address' },
      { type: 'value_error', loc: ['body', 'nickname'], msg: 'Value error, Nickname must be 3-30 characters' },
    ];
    expect(errorMessage(failed(detail), 'x')).toBe(
      'email: value is not a valid email address; nickname: Nickname must be 3-30 characters'
    );
  });

  it('says when the server cannot be reached', () => {
    expect(errorMessage({ request: {} }, 'x')).toMatch(/cannot be reached/);
  });

  it('falls back when there is nothing better', () => {
    expect(errorMessage(failed(undefined), 'Failed to save')).toBe('Failed to save');
    expect(errorMessage(undefined, 'Failed to save')).toBe('Failed to save');
  });
});
