// The session detail page, in the real page with the real calendar and a fake
// API (F5-04). F5-04 splits this page: these tests check what the user sees and
// the requests that leave the page, and must keep passing.
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { toast } from 'sonner';
import { renderWithClient } from '../test-utils';
import { GameSessionDetailPage } from './GameSessionDetailPage';

const mockNavigate = jest.fn();
const mockApi = { get: jest.fn(), post: jest.fn(), patch: jest.fn(), delete: jest.fn() };
let mockSession;
let mockGroupRole;
let mockMissing;

// virtual: Jest does not resolve the package (ESM only)
jest.mock(
  'react-router-dom',
  () => ({
    useNavigate: () => mockNavigate,
    useParams: () => ({ sessionId: 's1' }),
  }),
  { virtual: true }
);
// the same api function at every render, as in the app
const mockApiFn = () => mockApi;
const mockAuth = { api: mockApiFn, user: { id: 'u-me', nickname: 'ann' } };
jest.mock('../contexts/AuthContext', () => ({ useAuth: () => mockAuth }));
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn(), info: jest.fn() } }));

const person = (id, nickname, status) => ({ user_id: id, nickname, status, color: null });
const game = (id, name) => ({ id, canonical_name: name, min_players: 2, max_players: 4, metadata_sources: [] });
const GAMES = { 'game-a': game('game-a', 'Catan'), 'game-b': game('game-b', 'Carcassonne'), 'exp-1': game('exp-1', 'Seafarers') };

// Poll days are far from today: the calendar opens on the earliest of them.
const D1 = '2029-03-10T12:00:00.000Z';
const D2 = '2029-03-17T12:00:00.000Z';

const baseSession = (overrides = {}) => ({
  id: 's1',
  play_group_id: 'g1',
  created_by: 'u-bob',
  created_at: '2029-01-05T10:00:00Z',
  status: 'voting',
  date_selection_type: 'poll',
  game_selection_type: 'poll',
  date_poll: {
    options: [{ id: 'd1', date: D1, time: null }, { id: 'd2', date: D2, time: null }],
    votes: [{ option_id: 'd2', user_id: 'u-bob' }],
  },
  game_poll: {
    options: [
      { id: 'o1', boardgame_id: 'game-a', expansion_ids: [] },
      { id: 'o2', boardgame_id: 'game-b', expansion_ids: [] },
    ],
    votes: [{ option_id: 'o2', user_id: 'u-bob', expansion_ids: [] }],
  },
  participants: [person('u-me', 'ann', 'accepted'), person('u-bob', 'bob', 'accepted'), person('u-cy', 'cy', 'pending')],
  ...overrides,
});

beforeEach(() => {
  mockSession = baseSession();
  mockGroupRole = 'member';
  mockMissing = false;
  mockNavigate.mockReset();
  Object.values(mockApi).forEach((fn) => fn.mockReset().mockResolvedValue({ data: {} }));
  mockApi.get.mockImplementation((url) => {
    if (url === '/gamesessions/s1') {
      return mockMissing ? Promise.reject({ response: { status: 404 } }) : Promise.resolve({ data: mockSession });
    }
    if (url === '/playgroups/g1') {
      return Promise.resolve({
        data: { id: 'g1', name: 'Friday games', members: [{ user_id: 'u-me', role: mockGroupRole }] },
      });
    }
    if (url.startsWith('/boardgames/')) return Promise.resolve({ data: GAMES[url.split('/').pop()] });
    if (url.startsWith('/gamesessions/available-games/')) {
      return Promise.resolve({ data: { group_size: 3, games: [game('game-c', 'Azul')] } });
    }
    return Promise.reject(new Error(`unexpected GET ${url}`));
  });
  toast.success.mockReset();
  toast.error.mockReset();
});

const click = (element) => userEvent.click(element);
const clickText = async (text) => click(await screen.findByText(text));
const clickButton = async (name) => click(await screen.findByRole('button', { name }));
const pickDay = async (day) => click(await screen.findByRole('gridcell', { name: new RegExp(`^${day}( |$)`) }));
const lastPost = (url) => mockApi.post.mock.calls.filter((c) => c[0] === url).pop();

test('shows the group, the status, the participants and the games of a vote', async () => {
  renderWithClient(<GameSessionDetailPage />);

  expect(await screen.findByText('Friday games')).toBeInTheDocument();
  expect(screen.getByText('voting')).toBeInTheDocument();
  expect(screen.getByText('Participants (3)')).toBeInTheDocument();
  expect(screen.getByText('Creator')).toBeInTheDocument();
  expect(await screen.findByText('Catan')).toBeInTheDocument();
  expect(screen.getByText('Carcassonne')).toBeInTheDocument();
  // nothing to confirm yet: no submit while nothing is chosen
  expect(screen.getByTestId('submit-votes-btn')).toBeDisabled();
});

test('votes for a date and a game, and sends both', async () => {
  renderWithClient(<GameSessionDetailPage />);
  await clickText('Catan');
  await pickDay(10);
  const submit = screen.getByTestId('submit-votes-btn');
  expect(submit).toBeEnabled();
  await click(submit);

  await waitFor(() => expect(lastPost('/gamesessions/s1/vote/game')).toBeDefined());
  expect(lastPost('/gamesessions/s1/vote/date')[1]).toEqual({ option_ids: ['d1'] });
  expect(lastPost('/gamesessions/s1/vote/game')[1]).toEqual({ option_ids: ['o1'] });
  expect(toast.success).toHaveBeenCalledWith('Votes recorded!');
});

test('the votes already cast come back selected, and expansions go with their game', async () => {
  mockSession = baseSession({
    game_poll: {
      options: [{ id: 'o1', boardgame_id: 'game-a', expansion_ids: ['exp-1'] }],
      votes: [{ option_id: 'o1', user_id: 'u-me', expansion_ids: ['exp-1'] }],
    },
    date_poll: { options: [{ id: 'd1', date: D1, time: null }], votes: [{ option_id: 'd1', user_id: 'u-me' }] },
  });
  renderWithClient(<GameSessionDetailPage />);
  await screen.findByText('Seafarers');
  await click(await screen.findByTestId('submit-votes-btn'));

  await waitFor(() => expect(lastPost('/gamesessions/s1/vote/game')).toBeDefined());
  expect(lastPost('/gamesessions/s1/vote/game')[1]).toEqual({
    option_ids: ['o1'],
    expansion_votes: { o1: ['exp-1'] },
  });
});

test('a pending invitation can be accepted or declined', async () => {
  mockSession = baseSession({
    participants: [person('u-me', 'ann', 'pending'), person('u-bob', 'bob', 'accepted')],
  });
  renderWithClient(<GameSessionDetailPage />);

  expect(await screen.findByText("You've been invited to this session!")).toBeInTheDocument();
  expect(screen.queryByTestId('submit-votes-btn')).not.toBeInTheDocument();
  await click(screen.getByTestId('accept-btn'));

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/gamesessions/s1/respond', { status: 'accepted' }));
  expect(toast.success).toHaveBeenCalledWith("You're in!");
});

test('a participant can withdraw after confirming', async () => {
  renderWithClient(<GameSessionDetailPage />);
  await clickButton(/^withdraw$/i);
  const dialog = await screen.findByRole('alertdialog');
  await click(within(dialog).getByRole('button', { name: 'Withdraw' }));

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/gamesessions/s1/respond', { status: 'declined' }));
});

test('the creator cannot withdraw from their own session', async () => {
  mockSession = baseSession({ created_by: 'u-me' });
  renderWithClient(<GameSessionDetailPage />);
  await screen.findByText('Friday games');

  expect(screen.queryByRole('button', { name: /^withdraw$/i })).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: /cancel session/i })).toBeInTheDocument();
});

test('a member who did not create the session cannot cancel or finalize it', async () => {
  renderWithClient(<GameSessionDetailPage />);
  await screen.findByText('Friday games');

  expect(screen.queryByRole('button', { name: /cancel session/i })).not.toBeInTheDocument();
  expect(screen.queryByTestId('force-close-btn')).not.toBeInTheDocument();
});

test('an admin cancels the session after confirming', async () => {
  mockGroupRole = 'admin';
  renderWithClient(<GameSessionDetailPage />);
  await clickButton(/cancel session/i);
  const dialog = await screen.findByRole('alertdialog');
  await click(within(dialog).getByRole('button', { name: 'Cancel Session' }));

  await waitFor(() => expect(mockApi.patch).toHaveBeenCalledWith('/gamesessions/s1/cancel'));
  expect(toast.success).toHaveBeenCalledWith('Session cancelled');
});

test('an admin finalizes: the only leading options are preselected', async () => {
  mockGroupRole = 'admin';
  renderWithClient(<GameSessionDetailPage />);
  await click(await screen.findByTestId('force-close-btn'));

  const dialog = await screen.findByRole('alertdialog');
  // d2 and o2 have the only vote: preselected, so Finalize is enabled
  const finalize = within(dialog).getByRole('button', { name: 'Finalize' });
  expect(finalize).toBeEnabled();
  await click(finalize);

  await waitFor(() => expect(lastPost('/gamesessions/s1/force-close')).toBeDefined());
  expect(lastPost('/gamesessions/s1/force-close')[1]).toEqual({ date_option_id: 'd2', boardgame_option_id: 'o2' });
  expect(toast.success).toHaveBeenCalledWith('Session finalized');
});

test('with tied votes the admin must choose, and the banner says what is tied', async () => {
  mockGroupRole = 'admin';
  mockSession = baseSession({
    status: 'tie_break',
    date_poll: { options: [{ id: 'd1', date: D1, time: null }, { id: 'd2', date: D2, time: null }], votes: [] },
    game_poll: {
      options: [{ id: 'o1', boardgame_id: 'game-a', expansion_ids: [] }],
      votes: [{ option_id: 'o1', user_id: 'u-bob', expansion_ids: [] }],
    },
  });
  renderWithClient(<GameSessionDetailPage />);

  expect(await screen.findByText('Votes are tied')).toBeInTheDocument();
  expect(screen.getByText(/The date vote is tied\./)).toBeInTheDocument();
  await click(screen.getByTestId('tie-break-finalize-btn'));

  const dialog = await screen.findByRole('alertdialog');
  const finalize = within(dialog).getByRole('button', { name: 'Finalize' });
  expect(finalize).toBeDisabled(); // the date is tied: nothing preselected
  const options = within(dialog).getAllByText(/0 votes · tied/);
  await click(options[1]);
  expect(finalize).toBeEnabled();
  await click(finalize);

  await waitFor(() => expect(lastPost('/gamesessions/s1/force-close')).toBeDefined());
  expect(lastPost('/gamesessions/s1/force-close')[1]).toEqual({ date_option_id: 'd2', boardgame_option_id: 'o1' });
});

test('an admin adds a date to the poll and saves', async () => {
  mockGroupRole = 'admin';
  renderWithClient(<GameSessionDetailPage />);
  await clickButton(/edit/i);
  await pickDay(20);
  await clickButton(/save \(1\)/i);

  await waitFor(() => expect(lastPost('/gamesessions/s1/poll/date/options')).toBeDefined());
  expect(lastPost('/gamesessions/s1/poll/date/options')[1]).toEqual({ date: new Date(2029, 2, 20).toISOString() });
  expect(toast.success).toHaveBeenCalledWith('Date poll updated');
});

test('an admin adds a game to the poll from the list of the group', async () => {
  mockGroupRole = 'admin';
  renderWithClient(<GameSessionDetailPage />);
  await clickButton(/add game/i);
  await clickText('Azul');

  await waitFor(() => expect(lastPost('/gamesessions/s1/poll/game/options')).toBeDefined());
  expect(lastPost('/gamesessions/s1/poll/game/options')[1]).toEqual({ boardgame_id: 'game-c', expansion_ids: [] });
  expect(mockApi.get).toHaveBeenCalledWith('/gamesessions/available-games/g1');
});

test('an admin can remove only an option nobody voted for', async () => {
  mockGroupRole = 'admin';
  renderWithClient(<GameSessionDetailPage />);
  await screen.findByText('Catan');

  // o1 has no votes, o2 has one: a single remove button
  const removes = document.querySelectorAll('button.text-destructive.h-7');
  expect(removes).toHaveLength(1);
  await click(removes[0]);

  await waitFor(() => expect(mockApi.delete).toHaveBeenCalledWith('/gamesessions/s1/poll/game/options/o1'));
});

test('a closed session shows the final date and game', async () => {
  mockSession = baseSession({
    status: 'closed',
    final_date: D1,
    final_boardgame_id: 'game-a',
  });
  renderWithClient(<GameSessionDetailPage />);

  expect(await screen.findByText('Session Finalized')).toBeInTheDocument();
  expect(screen.getByText('Saturday, March 10, 2029')).toBeInTheDocument();
  expect(await screen.findAllByText('Catan')).not.toHaveLength(0);
  expect(screen.queryByTestId('submit-votes-btn')).not.toBeInTheDocument();
});

test('a fixed session shows its date and game', async () => {
  mockSession = baseSession({
    date_selection_type: 'fixed',
    fixed_date: D1,
    date_poll: null,
    game_selection_type: 'fixed',
    fixed_boardgame_id: 'game-a',
    fixed_expansion_ids: ['exp-1'],
    game_poll: null,
  });
  renderWithClient(<GameSessionDetailPage />);

  expect(await screen.findByText('Saturday, March 10, 2029')).toBeInTheDocument();
  expect(await screen.findByText('Catan')).toBeInTheDocument();
  expect(await screen.findByText('Seafarers')).toBeInTheDocument();
});

test('a session that is gone says so, and one that fails to load goes back to the list', async () => {
  mockMissing = true;
  const { unmount } = renderWithClient(<GameSessionDetailPage />);
  expect(await screen.findByTestId('session-not-found')).toBeInTheDocument();
  unmount();

  mockMissing = false;
  mockApi.get.mockRejectedValue({ response: { status: 500 } });
  renderWithClient(<GameSessionDetailPage />);
  await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith('/sessions'));
  expect(toast.error).toHaveBeenCalledWith('Failed to load session');
});
