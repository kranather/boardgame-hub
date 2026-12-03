import { act } from 'react';
import { createRoot } from 'react-dom/client';
import axios from 'axios';
import { AuthProvider, useAuth } from './AuthContext';

jest.mock('axios', () => ({ create: jest.fn(), get: jest.fn(), post: jest.fn() }));
jest.mock('../helpers/googleAuth', () => ({ signOutGoogleNative: jest.fn() }));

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
      get: jest.fn().mockRejectedValue({ response: { status: 401 } }),
      post: jest.fn().mockResolvedValue({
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

    for (const [config] of axios.create.mock.calls) {
      expect(config.headers.Authorization).toBeUndefined();
    }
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
      get: jest.fn().mockRejectedValue({ response: { status: 401 } }),
      post: jest.fn().mockResolvedValue({ data: { message: 'Sent.' } }),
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
      get: jest.fn().mockRejectedValue({ response: { status: 401 } }),
      post: jest.fn(),
      delete: jest.fn().mockResolvedValue({ data: { message: 'Account deleted' } }),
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
      get: jest.fn().mockReturnValue(meResult),
      post: jest.fn(),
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

  it('always sends the CSRF header, also without a token (cookie login)', async () => {
    localStorage.clear();
    await mount();

    auth.api();

    const config = axios.create.mock.calls.at(-1)[0];
    expect(config.withCredentials).toBe(true);
    expect(config.headers['X-Requested-With']).toBe('BoardGameHub');
    expect(config.headers.Authorization).toBeUndefined();
  });

  it('adds the Bearer token when there is one', async () => {
    localStorage.setItem('token', 'abc');
    // the token is valid: /auth/me answers, so it is not cleared
    await mount(Promise.resolve({ data: { id: 'u1', nickname: 'ann' } }));

    auth.api();

    const config = axios.create.mock.calls.at(-1)[0];
    expect(config.headers['X-Requested-With']).toBe('BoardGameHub');
    expect(config.headers.Authorization).toBe('Bearer abc');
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
      get: jest.fn().mockResolvedValue({ data: { id: 'u1', nickname: 'ann' } }),
      post: jest.fn().mockResolvedValue({ data: { access_token: 'renewed', user: { id: 'u1' } } }),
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

  it('a failed renewal keeps the user signed in', async () => {
    localStorage.setItem('token', 'old');
    instance.post.mockRejectedValue({ response: { status: 500 } });
    await mount();

    expect(auth.user).toEqual({ id: 'u1', nickname: 'ann' });
    expect(localStorage.getItem('token')).toBe('old');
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
