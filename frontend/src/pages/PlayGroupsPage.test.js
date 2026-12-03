// The groups list page, real page and fake API (F5-02): the requests it makes
// and how it reloads after a change.
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { toast } from 'sonner';
import { renderWithClient } from '../test-utils';
import { PlayGroupsPage } from './PlayGroupsPage';

const mockApi = { get: jest.fn(), post: jest.fn(), patch: jest.fn() };
let mockGroups;
let mockUser;
const mockUpdateUser = jest.fn();

jest.mock(
  'react-router-dom',
  () => ({ Link: ({ to, children }) => <a href={to}>{children}</a> }),
  { virtual: true }
);
const mockApiFn = () => mockApi;
jest.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({ api: mockApiFn, user: mockUser, updateUser: mockUpdateUser }),
}));
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

const member = (id, role) => ({ user_id: id, role, nickname: id, color: null });
const group = (id, name) => ({ id, name, members: [member('u-me', 'admin'), member('u-bob', 'member')] });

beforeEach(() => {
  mockGroups = [group('g1', 'Friday games')];
  mockUser = { id: 'u-me', preferred_group_id: null };
  mockUpdateUser.mockReset();
  mockApi.get.mockReset().mockImplementation(() => Promise.resolve({ data: mockGroups }));
  mockApi.post.mockReset().mockResolvedValue({ data: {} });
  mockApi.patch.mockReset().mockResolvedValue({ data: { id: 'u-me', preferred_group_id: 'g1' } });
  toast.success.mockReset();
  toast.error.mockReset();
});

test('lists the groups of the user', async () => {
  renderWithClient(<PlayGroupsPage />);

  expect(await screen.findByText('Friday games')).toBeInTheDocument();
  expect(mockApi.get).toHaveBeenCalledWith('/playgroups');
});

test('a group is created and the list is reloaded', async () => {
  renderWithClient(<PlayGroupsPage />);
  await screen.findByText('Friday games');

  await userEvent.click(screen.getByTestId('create-group-btn'));
  await userEvent.type(await screen.findByTestId('group-name-input'), 'Family');
  mockGroups = [group('g1', 'Friday games'), group('g2', 'Family')];
  await userEvent.click(screen.getByTestId('create-group-submit-btn'));

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/playgroups', { name: 'Family' }));
  expect(toast.success).toHaveBeenCalledWith('Group created!');
  expect(await screen.findByText('Family')).toBeInTheDocument();
});

test('a group is joined with its code, in capital letters', async () => {
  renderWithClient(<PlayGroupsPage />);
  await screen.findByText('Friday games');

  await userEvent.click(screen.getByTestId('join-group-btn'));
  await userEvent.type(await screen.findByTestId('invite-code-input'), 'ab12');
  await userEvent.click(screen.getByTestId('join-group-submit-btn'));

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/playgroups/join/AB12'));
  expect(toast.success).toHaveBeenCalledWith('Joined group successfully!');
});

test('a list that fails to load says so', async () => {
  mockApi.get.mockRejectedValue({ response: { status: 500 } });
  renderWithClient(<PlayGroupsPage />);

  await waitFor(() => expect(toast.error).toHaveBeenCalledWith('Failed to load groups'));
});

test('a group is set as the preferred one', async () => {
  renderWithClient(<PlayGroupsPage />);
  await screen.findByText('Friday games');
  const star = document.querySelector('a[href="/groups/g1"] button');
  await userEvent.click(star);

  await waitFor(() => expect(mockApi.patch).toHaveBeenCalledWith('/users/me', { preferred_group_id: 'g1' }));
  expect(mockUpdateUser).toHaveBeenCalled();
});
