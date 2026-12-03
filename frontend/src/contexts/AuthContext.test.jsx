import { act } from 'react';
import { createRoot } from 'react-dom/client';
import axios from 'axios';
import { AuthProvider, useAuth } from './AuthContext';
import { toast } from 'sonner';
import { queryClient } from '../lib/queryClient';

vi.mock('axios', () => ({ default: { create: vi.fn(), get: vi.fn(), post: vi.fn() } }));
vi.mock('../helpers/googleAuth', () => ({ signOutGoogleNative: vi.fn() }));
vi.mock('sonner', () => ({ toast: { info: vi.fn(), success: vi.fn(), error: vi.fn() } }));
// The client of src/lib/api.js, tested there; here it is the instance each
// test gives to axios.create, and the 401 handler is kept to call it.
const mockClient = { onUnauthorized: null };
vi.mock('../lib/api', async () => {
  const actual = await vi.importActual('../lib/api');
  return {
    ...actual,
    // a plain function: CRA resets every vi.fn before each test (resetMocks)
    createApiClient: (options) => {
      mockClient.onUnauthorized = options.onUnauthorized;
      return axios.create();
    },
  };
});

globalThis.IS_REACT_ACT_ENVIRONMENT = true;

describe('AuthContext.register', () => {
  let container;
  let root;
  let auth;
  let instance;

  const Probe = () => {
    auth = useAuth();
    return null;
  };

  beforeEach(async () => {
    localStorage.clear();
    instance = {
      // Not logged in: /auth/me fails on mount.
      get: vi.fn().mockRejectedValue({ response: { status: 401 } }),
      post: vi.fn().mockResolvedValue({
        data: { message: 'Registration successful. Please check your email.' },
      }),
    };
    axios.create.mockReset().mockReturnValue(instance);

    container = document.createElement('div');
    root = createRoot(container);
    await act(async () => {
      root.render(
        <AuthProvider>
          <Probe />
        </AuthProvider>
      );
    });
  });

  afterEach(() => {
    act(() => root.unmount());
  });

  it('does not store a token or log the user in', async () => {
    await act(async () => {
      await auth.register('new@example.com', 'secret123', 'newbie');
    });

    expect(localStorage.getItem('token')).toBeNull();
    expect(auth.token).toBeNull();
    expect(auth.user).toBeNull();
  });

  it('keeps API calls unauthenticated after a page reload', async () => {
    await act(async () => {
      await auth.register('new@example.com', 'secret123', 'newbie');
    });

    // Simulate a reload: a fresh provider reads the token from localStorage.
    act(() => root.unmount());
    axios.create.mockClear();
    root = createRoot(container);
    await act(async () => {
      root.render(
        <AuthProvider>
          <Probe />
        </AuthProvider>
      );
    });

    // no "undefined" token was stored: the client sends no Bearer
    expect(localStorage.getItem('token')).toBeNull();
    expect(axios.create).toHaveBeenCalled();
  });

  it('sends only the fields the backend accepts and returns its message', async () => {
    let result;
    await act(async () => {
      result = await auth.register('new@example.com', 'secret123', 'newbie');
    });

    expect(instance.post).toHaveBeenCalledWith('/auth/register', {
      email: 'new@example.com',
      password: 'secret123',
      nickname: 'newbie',
    });
    expect(result).toEqual({ message: 'Registration successful. Please check your email.' });
  });
});

describe('AuthContext.resendVerification', () => {
  let container;
  let root;
  let auth;
  let instance;

  const Probe = () => {
    auth = useAuth();
    return null;
  };

  beforeEach(async () => {
    localStorage.clear();
    instance = {
      get: vi.fn().mockRejectedValue({ response: { status: 401 } }),
      post: vi.fn().mockResolvedValue({ data: { message: 'Sent.' } }),
    };
    axios.create.mockReset().mockReturnValue(instance);
    container = document.createElement('div');
    root = createRoot(container);
    await act(async () => {
      root.render(
        <AuthProvider>
          <Probe />
        </AuthProvider>
      );
    });
  });

  afterEach(async () => {
    await act(async () => root.unmount());
  });

  it('posts the email and returns the message of the backend', async () => {
    let message;
    await act(async () => {
      message = await auth.resendVerification('ann@example.com');
    });

    expect(instance.post).toHaveBeenCalledWith('/auth/resend-verification', {
      email: 'ann@example.com',
    });
    expect(message).toBe('Sent.');
  });
});

describe('AuthContext.deleteAccount', () => {
  let container;
  let root;
  let auth;
  let instance;

  const Probe = () => {
    auth = useAuth();
    return null;
  };

  beforeEach(async () => {
    localStorage.clear();
    localStorage.setItem('token', 'abc');
    instance = {
      get: vi.fn().mockRejectedValue({ response: { status: 401 } }),
      post: vi.fn(),
      delete: vi.fn().mockResolvedValue({ data: { message: 'Account deleted' } }),
    };
    axios.create.mockReset().mockReturnValue(instance);
    axios.post.mockReset().mockResolvedValue({});
    container = document.createElement('div');
    root = createRoot(container);
    await act(async () => {
      root.render(
        <AuthProvider>
          <Probe />
        </AuthProvider>
      );
    });
  });

  afterEach(async () => {
    await act(async () => root.unmount());
  });

  it('sends the nickname and the calendar choice, then clears the local session', async () => {
    await act(async () => {
      await auth.deleteAccount('Ann', true);
    });

    expect(instance.delete).toHaveBeenCalledWith('/users/me', {
      data: { confirm_nickname: 'Ann', delete_google_calendar: true },
    });
    expect(localStorage.getItem('token')).toBeNull();
    expect(axios.post).toHaveBeenCalledWith(expect.stringContaining('/auth/logout'), {}, expect.anything());
  });

  it('does not log out when the backend refuses', async () => {
    instance.delete.mockRejectedValue({ response: { status: 400 } });

    await act(async () => {
      await expect(auth.deleteAccount('Wrong', false)).rejects.toBeDefined();
    });

    expect(axios.post).not.toHaveBeenCalled();
  });
});

describe('AuthContext api client', () => {
  let container;
  let root;
  let auth;

  const Probe = () => {
    auth = useAuth();
    return null;
  };

  const mount = async (meResult = Promise.reject({ response: { status: 401 } })) => {
    axios.create.mockReset().mockReturnValue({
      get: vi.fn().mockReturnValue(meResult),
      post: vi.fn(),
    });
    container = document.createElement('div');
    root = createRoot(container);
    await act(async () => {
      root.render(
        <AuthProvider>
          <Probe />
        </AuthProvider>
      );
    });
  };

  afterEach(async () => {
    await act(async () => root.unmount());
    localStorage.clear();
  });

  it('gives the same client to every page (F5-01)', async () => {
    await mount();

    expect(auth.api()).toBe(auth.api());
    expect(axios.create).toHaveBeenCalledTimes(1);
  });

  it('a 401 while signed in ends the session and says so', async () => {
    localStorage.setItem('token', 'abc');
    await mount(Promise.resolve({ data: { id: 'u1', nickname: 'ann' } }));
    expect(auth.user).not.toBeNull();

    await act(async () => mockClient.onUnauthorized());

    expect(auth.user).toBeNull();
    expect(localStorage.getItem('token')).toBeNull();
    expect(toast.info).toHaveBeenCalled();
  });

  it('a 401 while signed out (a wrong password) changes nothing', async () => {
    toast.info.mockClear();
    await mount();

    await act(async () => mockClient.onUnauthorized());

    expect(auth.user).toBeNull();
    expect(toast.info).not.toHaveBeenCalled();
  });
});

describe('AuthContext session renewal (F5-10)', () => {
  let container;
  let root;
  let auth;
  let instance;

  const Probe = () => {
    auth = useAuth();
    return null;
  };

  const mount = async () => {
    container = document.createElement('div');
    root = createRoot(container);
    await act(async () => {
      root.render(
        <AuthProvider>
          <Probe />
        </AuthProvider>
      );
    });
  };

  beforeEach(() => {
    localStorage.clear();
    instance = {
      get: vi.fn().mockResolvedValue({ data: { id: 'u1', nickname: 'ann' } }),
      post: vi.fn().mockResolvedValue({ data: { access_token: 'renewed', user: { id: 'u1' } } }),
    };
    axios.create.mockReset().mockReturnValue(instance);
    axios.post.mockReset().mockResolvedValue({});
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    localStorage.clear();
  });

  it('renews a stored token at start', async () => {
    localStorage.setItem('token', 'old');
    await mount();

    expect(instance.post).toHaveBeenCalledWith('/auth/refresh');
    expect(localStorage.getItem('token')).toBe('renewed');
  });

  it('with a cookie login renews but stores no token in the page', async () => {
    await mount();

    expect(instance.post).toHaveBeenCalledWith('/auth/refresh');
    expect(localStorage.getItem('token')).toBeNull();
  });

  it('a token left in the page by an older login moves to the cookie (F5-10)', async () => {
    localStorage.setItem('token', 'old');
    // the backend answers the renewal with the cookie and no token
    instance.post.mockResolvedValue({ data: { user: { id: 'u1' } } });
    await mount();

    expect(localStorage.getItem('token')).toBeNull();
    expect(auth.token).toBeNull();
    expect(auth.user).toEqual({ id: 'u1', nickname: 'ann' });
  });

  it('a web login has no token to store: the session is the cookie', async () => {
    instance.get.mockRejectedValue({ response: { status: 401 } });
    instance.post.mockResolvedValue({ data: { user: { id: 'u1', nickname: 'ann' } } });
    await mount();

    await act(async () => {
      await auth.login('ann', 'a-long-password');
    });

    expect(instance.post).toHaveBeenCalledWith('/auth/login', { identifier: 'ann', password: 'a-long-password' });
    expect(localStorage.getItem('token')).toBeNull();
    expect(auth.user).toEqual({ id: 'u1', nickname: 'ann' });
  });

  it('a failed renewal keeps the user signed in', async () => {
    localStorage.setItem('token', 'old');
    instance.post.mockRejectedValue({ response: { status: 500 } });
    await mount();

    expect(auth.user).toEqual({ id: 'u1', nickname: 'ann' });
    expect(localStorage.getItem('token')).toBe('old');
  });

  it('sign out empties the cache of server data, so the next user does not see it (F5-02)', async () => {
    localStorage.setItem('token', 'old');
    await mount();
    queryClient.setQueryData(['groups'], [{ id: 'g1' }]);

    await act(async () => {
      await auth.logout();
    });

    expect(queryClient.getQueryData(['groups'])).toBeUndefined();
  });

  it('a 401 while signed in also empties the cache', async () => {
    localStorage.setItem('token', 'abc');
    await mount();
    queryClient.setQueryData(['groups'], [{ id: 'g1' }]);

    await act(async () => mockClient.onUnauthorized());

    expect(queryClient.getQueryData(['groups'])).toBeUndefined();
  });

  it('sign out of all devices calls the backend, then signs out here', async () => {
    localStorage.setItem('token', 'old');
    await mount();

    await act(async () => {
      await auth.logoutAll();
    });

    expect(instance.post).toHaveBeenCalledWith('/auth/logout-all');
    expect(localStorage.getItem('token')).toBeNull();
    expect(auth.user).toBeNull();
  });
});
