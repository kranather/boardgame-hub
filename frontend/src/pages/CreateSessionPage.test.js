// The session creation wizard, end to end in the page (F5-11): the real page
// and ui components, a fake API. The point is the request it sends at the end:
// F5-03 will split this page, and these tests must keep passing.
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { toast } from 'sonner';
import { renderWithClient } from '../test-utils';
import { CreateSessionPage } from './CreateSessionPage';

const mockNavigate = jest.fn();
let mockSearch = '';
const mockApi = { get: jest.fn(), post: jest.fn() };
let mockUser;

// virtual: Jest does not resolve the package (ESM only)
jest.mock(
  'react-router-dom',
  () => ({
    useNavigate: () => mockNavigate,
    useSearchParams: () => [new URLSearchParams(mockSearch)],
  }),
  { virtual: true }
);
// api is the same function at every render, as in the app (useCallback):
// the page reloads the groups whenever it changes
const mockApiFn = () => mockApi;
jest.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({ api: mockApiFn, user: mockUser }),
}));
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn(), info: jest.fn() } }));

const ME = { user_id: 'u-me', nickname: 'ann', role: 'admin', joined_at: '2029-01-01T00:00:00Z', color: '#111111' };
const BOB = { user_id: 'u-bob', nickname: 'bob', role: 'member', joined_at: '2029-01-02T00:00:00Z', color: null };
const GROUP = { id: 'g1', name: 'Friday games', members: [ME, BOB] };
const OTHER_GROUP = { id: 'g2', name: 'Family', members: [ME] };

const game = (id, name) => ({
  id, canonical_name: name, min_players: 2, max_players: 4, incompatible: false,
  is_best: false, owners: [{ user_id: 'u-me', nickname: 'ann', preferred_color: null }],
  metadata_sources: [], genres: [], categories: [], created_at: '2029-01-01T00:00:00Z',
});
const GAMES = [game('game-a', 'Catan'), game('game-b', 'Carcassonne')];

const answer = (groups) => (url) => {
  if (url === '/playgroups') return Promise.resolve({ data: groups });
  if (url.startsWith('/gamesessions/available-games/')) {
    return Promise.resolve({ data: { group_size: 2, games: GAMES } });
  }
  return Promise.reject(new Error(`unexpected GET ${url}`));
};

// The calendar opens on the current month and disables past days: the tests
// move it to next month and pick days there, so they work on any date.
const today = new Date();
const inNextMonth = (day) => new Date(today.getFullYear(), today.getMonth() + 1, day);

beforeEach(() => {
  mockSearch = '';
  mockUser = { id: 'u-me', nickname: 'ann', preferred_group_id: null };
  mockNavigate.mockReset();
  mockApi.get.mockReset().mockImplementation(answer([GROUP]));
  mockApi.post.mockReset().mockResolvedValue({ data: { id: 'new-session' } });
  toast.error.mockReset();
  toast.success.mockReset();
});

const click = (element) => userEvent.click(element);
const next = async (step) => click(await screen.findByTestId(`step${step}-next-btn`));
const showNextMonth = async () => click(await screen.findByRole('button', { name: /next month/i }));
const pickDay = async (day) => click(await screen.findByRole('gridcell', { name: String(day) }));
const submit = async () => click(await screen.findByTestId('create-session-submit-btn'));
const sentPayload = () => mockApi.post.mock.calls[0][1];

test('a single group is chosen by itself, and a fixed date and game are sent', async () => {
  renderWithClient(<CreateSessionPage />);

  // one group: straight to the participants, everyone selected
  expect(await screen.findByText('bob')).toBeInTheDocument();
  await next(2);

  await showNextMonth();
  await pickDay(15); // Fixed Date is the default
  await next(3);

  await click(await screen.findByText('Catan')); // Single Game is the default
  await next(4);

  await submit();

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledTimes(1));
  expect(mockApi.post.mock.calls[0][0]).toBe('/gamesessions');
  expect(sentPayload()).toEqual({
    play_group_id: 'g1',
    date_selection_type: 'fixed',
    fixed_date: inNextMonth(15).toISOString(),
    game_selection_type: 'fixed',
    fixed_boardgame_id: 'game-a',
    fixed_expansion_ids: [],
    game_source: 'group',
    invited_user_ids: ['u-me', 'u-bob'],
  });
  expect(toast.success).toHaveBeenCalledWith('Session created!');
  expect(mockNavigate).toHaveBeenCalledWith('/sessions/new-session');
});

test('a date poll and a game poll send their options', async () => {
  renderWithClient(<CreateSessionPage />);
  await screen.findByText('bob');
  await next(2);

  await click(await screen.findByText('Date Poll'));
  await showNextMonth();
  await pickDay(15);
  await pickDay(16);
  await next(3);

  await click(await screen.findByText('Game Poll'));
  await click(await screen.findByText('Catan'));
  await click(await screen.findByText('Carcassonne'));
  await next(4);

  await submit();

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledTimes(1));
  const payload = sentPayload();
  expect(payload.date_selection_type).toBe('poll');
  expect(payload.date_options.map((o) => o.date).sort()).toEqual(
    [inNextMonth(15).toISOString(), inNextMonth(16).toISOString()].sort()
  );
  expect(payload.game_selection_type).toBe('poll');
  expect(payload.game_options).toEqual([
    { boardgame_id: 'game-a', expansion_ids: [] },
    { boardgame_id: 'game-b', expansion_ids: [] },
  ]);
  expect(payload.fixed_date).toBeUndefined();
  expect(payload.fixed_boardgame_id).toBeUndefined();
});

test('with several groups the user picks one before going on', async () => {
  mockApi.get.mockImplementation(answer([GROUP, OTHER_GROUP]));
  renderWithClient(<CreateSessionPage />);

  const nextButton = await screen.findByTestId('step1-next-btn');
  expect(nextButton).toBeDisabled();

  await click(await screen.findByText('Family'));
  expect(nextButton).toBeEnabled();
  await next(1);

  // only the members of that group are offered
  const step = await screen.findByTestId('step2-next-btn');
  expect(screen.queryByText('bob')).not.toBeInTheDocument();
  expect(step).toBeEnabled();
});

test('the preferred group of the user is chosen by itself', async () => {
  mockApi.get.mockImplementation(answer([GROUP, OTHER_GROUP]));
  mockUser = { ...mockUser, preferred_group_id: 'g1' };
  renderWithClient(<CreateSessionPage />);

  expect(await screen.findByText('bob')).toBeInTheDocument();
});

test('a participant left out is not invited, and with nobody left one cannot go on', async () => {
  renderWithClient(<CreateSessionPage />);

  await click(await screen.findByText('bob'));
  await next(2);
  await showNextMonth();
  await pickDay(20);
  await next(3);
  await click(await screen.findByText('Carcassonne'));
  await next(4);
  await submit();

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledTimes(1));
  expect(sentPayload().invited_user_ids).toEqual(['u-me']);
});

test('nothing can be skipped: no date or no game, no next step', async () => {
  renderWithClient(<CreateSessionPage />);
  await screen.findByText('bob');
  await next(2);

  expect(screen.getByTestId('step3-next-btn')).toBeDisabled();
  await showNextMonth();
  await pickDay(15);
  await next(3);

  const step4 = await screen.findByTestId('step4-next-btn');
  expect(step4).toBeDisabled();
});

test('a refused creation shows the reason and stays on the page', async () => {
  mockApi.post.mockRejectedValue({
    response: { status: 422, data: { detail: [{ loc: ['body', 'deadline'], msg: 'Value error, deadline is in the past' }] } },
  });
  renderWithClient(<CreateSessionPage />);
  await screen.findByText('bob');
  await next(2);
  await showNextMonth();
  await pickDay(15);
  await next(3);
  await click(await screen.findByText('Catan'));
  await next(4);

  await submit();

  await waitFor(() => expect(toast.error).toHaveBeenCalledWith('deadline: deadline is in the past'));
  expect(mockNavigate).not.toHaveBeenCalled();
  expect(within(document.body).getByTestId('create-session-submit-btn')).toBeEnabled();
});

test('editions of the same game are one entry; the user can pick a specific edition (F5-15)', async () => {
  const edition = (id, name, year, owner) => ({
    ...game(id, name),
    year_released: year,
    edition_group: 'blood rage',
    owners: [{ user_id: owner.user_id, nickname: owner.nickname, is_me: owner.user_id === 'u-me' }],
  });
  const editions = [
    edition('rage-1', 'Blood Rage', 2015, ME),
    edition('rage-2', 'Blood Rage (Second Edition)', 2022, BOB),
  ];
  mockApi.get.mockImplementation((url) =>
    url === '/playgroups'
      ? Promise.resolve({ data: [GROUP] })
      : Promise.resolve({ data: { group_size: 2, games: [...editions, game('game-b', 'Carcassonne')] } })
  );
  renderWithClient(<CreateSessionPage />);
  await screen.findByText('bob');
  await next(2);
  await showNextMonth();
  await pickDay(15);
  await next(3);

  // one row for the two editions, owned by both
  expect(await screen.findAllByTestId('fixed-game-select')).toHaveLength(2);
  expect(screen.getByText('Owned by you, bob')).toBeInTheDocument();
  await click(screen.getByTestId('game-editions-toggle'));
  await click((await screen.findAllByTestId('game-edition-select'))[1]);
  await next(4);
  await submit();

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledTimes(1));
  expect(sentPayload().fixed_boardgame_id).toBe('rage-2');
});

test('choosing the entry of several editions picks the first edition the group can play (F5-15)', async () => {
  const edition = (id, name, extra) => ({ ...game(id, name), edition_group: 'blood rage', owners: [], ...extra });
  mockApi.get.mockImplementation((url) =>
    url === '/playgroups'
      ? Promise.resolve({ data: [GROUP] })
      : Promise.resolve({
          data: {
            group_size: 2,
            games: [edition('rage-1', 'Blood Rage', {}), edition('rage-2', 'Blood Rage (Second Edition)', {})],
          },
        })
  );
  renderWithClient(<CreateSessionPage />);
  await screen.findByText('bob');
  await next(2);
  await showNextMonth();
  await pickDay(15);
  await next(3);
  await click(await screen.findByTestId('fixed-game-select'));
  await next(4);
  await submit();

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledTimes(1));
  expect(sentPayload().fixed_boardgame_id).toBe('rage-1');
});
