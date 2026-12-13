// The home page, with a fake API (GH-24): the notifications live in the header
// and in /notifications, not in a card here.
import { render, screen } from '@testing-library/react';
import { DashboardPage } from './DashboardPage';

const mockApi = { get: vi.fn() };

// virtual: Jest does not resolve the package (ESM only)
vi.mock('react-router-dom', () => ({ Link: ({ to, children }) => <a href={to}>{children}</a> }));
// the same api function at every render, as in the app
const mockApiFn = () => mockApi;
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ api: mockApiFn, user: { nickname: 'ann' } }) }));

test('shows the groups and sessions cards, and nothing about notifications', async () => {
  mockApi.get.mockResolvedValue({ data: [] });
  render(<DashboardPage />);

  expect(await screen.findByText('Active Sessions')).toBeInTheDocument();
  expect(screen.getByText("Groups you're part of")).toBeInTheDocument();
  expect(screen.queryByText('Notifications')).not.toBeInTheDocument();
  expect(screen.queryByText('Unread messages')).not.toBeInTheDocument();
  expect(mockApi.get.mock.calls.map(([url]) => url)).toEqual(['/gamesessions?include_closed=false', '/playgroups']);
});
