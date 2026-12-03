// The group page, real page and fake API (F5-02): what it loads, and that it
// reloads after a change of the members.
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { toast } from 'sonner';
import { renderWithClient } from '../test-utils';
import { PlayGroupDetailPage } from './PlayGroupDetailPage';

const mockNavigate = jest.fn();
const mockApi = { get: jest.fn(), post: jest.fn(), patch: jest.fn(), delete: jest.fn() };
let mockGroup;

jest.mock(
  'react-router-dom',
  () => ({
    Link: ({ to, children }) => <a href={to}>{children}</a>,
    useNavigate: () => mockNavigate,
    useParams: () => ({ groupId: 'g1' }),
  }),
  { virtual: true }
);
const mockApiFn = () => mockApi;
const mockAuth = { api: mockApiFn, user: { id: 'u-me', nickname: 'ann' } };
jest.mock('../contexts/AuthContext', () => ({ useAuth: () => mockAuth }));
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

const member = (id, role) => ({ user_id: id, role, nickname: id, color: null, joined_at: '2029-01-01T00:00:00Z' });

beforeEach(() => {
  mockGroup = { id: 'g1', name: 'Friday games', members: [member('u-me', 'admin'), member('u-bob', 'member')] };
  mockNavigate.mockReset();
  Object.values(mockApi).forEach((fn) => fn.mockReset().mockResolvedValue({ data: {} }));
  mockApi.get.mockImplementation((url) => {
    if (url === '/playgroups/g1') return Promise.resolve({ data: mockGroup });
    if (url.startsWith('/gamesessions?group_id=g1')) return Promise.resolve({ data: [] });
    return Promise.reject(new Error(`unexpected GET ${url}`));
  });
  toast.success.mockReset();
  toast.error.mockReset();
});

test('shows the group and its members', async () => {
  renderWithClient(<PlayGroupDetailPage />);

  expect(await screen.findByText('Friday games')).toBeInTheDocument();
  expect(screen.getByText('u-bob')).toBeInTheDocument();
  expect(mockApi.get).toHaveBeenCalledWith('/gamesessions?group_id=g1&include_closed=true');
});

test('a group that fails to load sends the user back to the list', async () => {
  mockApi.get.mockRejectedValue({ response: { status: 500 } });
  renderWithClient(<PlayGroupDetailPage />);

  await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith('/groups'));
  expect(toast.error).toHaveBeenCalledWith('Failed to load group');
});

test('an admin promotes a member and the group is reloaded', async () => {
  renderWithClient(<PlayGroupDetailPage />);
  await screen.findByText('u-bob');
  const menus = document.querySelectorAll('button.rounded-full');
  // the "more" button of the row of bob
  const more = [...menus].find((b) => b.querySelector('svg.lucide-ellipsis-vertical, svg.lucide-more-vertical'));
  await userEvent.click(more);
  mockGroup = { ...mockGroup, members: [member('u-me', 'admin'), member('u-bob', 'admin')] };
  await userEvent.click(await screen.findByText('Promote to Admin'));

  await waitFor(() => expect(mockApi.patch).toHaveBeenCalledWith('/playgroups/g1/members/u-bob/promote'));
  expect(toast.success).toHaveBeenCalledWith('Member promoted to admin');
  // reloaded: bob is an admin now, so there is nothing left to promote
  await waitFor(() => expect(mockApi.get.mock.calls.filter((c) => c[0] === '/playgroups/g1').length).toBeGreaterThan(1));
});

test('a member leaves the group after confirming', async () => {
  renderWithClient(<PlayGroupDetailPage />);
  await userEvent.click(await screen.findByTestId('leave-group-btn'));
  await userEvent.click(await screen.findByTestId('leave-group-confirm'));

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/playgroups/g1/leave'));
  expect(mockNavigate).toHaveBeenCalledWith('/groups');
});

test('an invitation code is created and shown', async () => {
  mockApi.post.mockResolvedValue({ data: { code: 'XYZ123' } });
  renderWithClient(<PlayGroupDetailPage />);
  await userEvent.click(await screen.findByTestId('create-invite-btn'));

  expect(await screen.findByTestId('invite-code-display')).toHaveValue('XYZ123');
  expect(mockApi.post).toHaveBeenCalledWith('/playgroups/g1/invitations');
});
