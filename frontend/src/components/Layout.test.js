// The notifications of the layout are polled every 30 s, but not while the tab
// is hidden (F5-02), and reloaded when the user comes back to it.
import { act, screen } from '@testing-library/react';
import { focusManager } from '@tanstack/react-query';
import { renderWithClient } from '../test-utils';
import { Layout } from './Layout';

const mockApi = { get: jest.fn(), patch: jest.fn(), post: jest.fn() };

jest.mock(
  'react-router-dom',
  () => ({
    Link: ({ to, children }) => <a href={to}>{children}</a>,
    useLocation: () => ({ pathname: '/dashboard' }),
    useNavigate: () => jest.fn(),
  }),
  { virtual: true }
);
const mockApiFn = () => mockApi;
const mockAuth = { api: mockApiFn, user: { id: 'u-me', nickname: 'ann' }, logout: jest.fn() };
jest.mock('../contexts/AuthContext', () => ({ useAuth: () => mockAuth }));
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

const notificationCalls = () => mockApi.get.mock.calls.filter((c) => c[0] === '/notifications?limit=100').length;

beforeEach(() => {
  jest.useFakeTimers();
  mockApi.get.mockReset().mockResolvedValue({
    data: [{ id: 'n1', type: 'session_invite', message: 'You are invited', read: false, created_at: '2029-01-01T10:00:00Z', data: {} }],
  });
  focusManager.setFocused(true);
});

afterEach(() => {
  focusManager.setFocused(undefined);
  jest.useRealTimers();
});

test('polls the notifications every 30 seconds while the tab is shown', async () => {
  renderWithClient(<Layout><p>page</p></Layout>);
  await act(async () => {});
  expect(notificationCalls()).toBe(1);

  await act(async () => { jest.advanceTimersByTime(30000); });
  expect(notificationCalls()).toBe(2);
  await act(async () => { jest.advanceTimersByTime(30000); });
  expect(notificationCalls()).toBe(3);
  expect(screen.getByText('page')).toBeInTheDocument();
});

test('stops polling while the tab is hidden and reloads when it is shown again', async () => {
  renderWithClient(<Layout><p>page</p></Layout>);
  await act(async () => {});
  expect(notificationCalls()).toBe(1);

  act(() => focusManager.setFocused(false));
  await act(async () => { jest.advanceTimersByTime(120000); });
  expect(notificationCalls()).toBe(1);

  await act(async () => { focusManager.setFocused(true); });
  expect(notificationCalls()).toBe(2);
});
