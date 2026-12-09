// The library page, in the real page with a fake API (F5-05). F5-05 splits this
// page: these tests check what the user sees and the requests that leave it,
// and must keep passing.
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { toast } from 'sonner';
import { renderWithClient } from '../test-utils';
import { LibraryPage } from './LibraryPage';

const mockNavigate = vi.fn();
const mockApi = { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() };
let mockLibrary;
let mockImportStatus;
let mockUser;

// virtual: Jest does not resolve the package (ESM only)
vi.mock('react-router-dom', () => ({ useNavigate: () => mockNavigate }));
// the same api function at every render, as in the app
const mockApiFn = () => mockApi;
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ api: mockApiFn, user: mockUser }) }));
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }));

const game = (id, name, extra = {}) => ({
  id, canonical_name: name, min_players: 2, max_players: 4, playing_time: 60, weight: 2.5,
  year_released: 2015, categories: ['Strategy', 'Family', 'Economic'], bgg_id: 100, ...extra,
});
const CATAN = game('g1', 'Catan');
const AZUL = game('g2', 'Azul', { bgg_id: null, categories: [] });
const SEAFARERS = game('x1', 'Seafarers', { subtype: 'boardgameexpansion' });

beforeEach(() => {
  mockLibrary = [CATAN, AZUL];
  mockImportStatus = { status: 'idle' };
  mockUser = { id: 'u-me', nickname: 'ann', bgg_username: 'ann_bgg' };
  mockNavigate.mockReset();
  Object.values(mockApi).forEach((fn) => fn.mockReset().mockResolvedValue({ data: {} }));
  mockApi.get.mockImplementation((url) => {
    if (url.startsWith('/library')) return Promise.resolve({ data: { games: mockLibrary } });
    if (url === '/bgg/import-collection/status') return Promise.resolve({ data: mockImportStatus });
    if (url.startsWith('/boardgames/')) {
      return Promise.resolve({ data: { ...CATAN, description: 'Trade and build.', genres: ['Dice Rolling'], average_rating: 7.1 } });
    }
    if (url.startsWith('/bgg/search')) {
      return Promise.resolve({ data: { results: [{ bgg_id: 321, name: 'Carcassonne', year: 2000 }] } });
    }
    return Promise.reject(new Error(`unexpected GET ${url}`));
  });
  toast.success.mockReset();
  toast.error.mockReset();
});

const click = (element) => userEvent.click(element);
const libraryCalls = () => mockApi.get.mock.calls.map((c) => c[0]).filter((u) => u.startsWith('/library'));

test('shows the games, the count of games without expansions, and the hidden ones', async () => {
  mockLibrary = [CATAN, AZUL, SEAFARERS, { ...game('g3', 'Hidden one'), is_visible: false }];
  renderWithClient(<LibraryPage />);

  expect(await screen.findByText('Catan')).toBeInTheDocument();
  expect(screen.getByText('3 games in your collection')).toBeInTheDocument();
  expect(screen.getByText('Expansions')).toBeInTheDocument();
  expect(screen.getByText('Seafarers')).toBeInTheDocument();
  expect(screen.getByTestId('library-visibility-hint')).toHaveTextContent('1 hidden.');
  // the BGG badge only for games that come from BGG
  expect(screen.getAllByText('BGG').length).toBeGreaterThan(0);
});

test('an empty library invites to import from BGG, and that opens the search', async () => {
  mockLibrary = [];
  renderWithClient(<LibraryPage />);

  expect(await screen.findByText('No Games Yet')).toBeInTheDocument();
  await click(screen.getByRole('button', { name: /import from bgg/i }));
  expect(await screen.findByText('Search BoardGameGeek')).toBeInTheDocument();
});

test('typing in the search asks the library for it', async () => {
  renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  await userEvent.type(screen.getByTestId('library-search-input'), 'az');

  await waitFor(() => expect(libraryCalls()).toContain('/library?search=az'));
});

test('the players filter asks the library for games playable with that many players', async () => {
  renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  await click(screen.getByRole('combobox'));
  await click(await screen.findByRole('option', { name: '3 players' }));

  await waitFor(() => expect(libraryCalls()).toContain('/library?players=3'));
});

test('"Best only" works once a number of players is chosen (GH-13)', async () => {
  renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  const bestOnly = screen.getByRole('switch', { name: 'Best only' });
  expect(bestOnly).toBeDisabled();

  await click(screen.getByRole('combobox'));
  await click(await screen.findByRole('option', { name: '2 players' }));
  await waitFor(() => expect(bestOnly).toBeEnabled());
  await click(bestOnly);

  await waitFor(() => expect(libraryCalls()).toContain('/library?players=2&best_only=true'));
});

test('"Best only" turns off when the players go back to "Any"', async () => {
  renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  await click(screen.getByRole('combobox'));
  await click(await screen.findByRole('option', { name: '2 players' }));
  await click(screen.getByRole('switch', { name: 'Best only' }));
  await waitFor(() => expect(libraryCalls()).toContain('/library?players=2&best_only=true'));

  await click(screen.getByRole('combobox'));
  await click(await screen.findByRole('option', { name: 'Any players' }));

  const bestOnly = screen.getByRole('switch', { name: 'Best only' });
  await waitFor(() => expect(bestOnly).toBeDisabled());
  expect(bestOnly).not.toBeChecked();
});

test('a game is removed from the library', async () => {
  renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  const card = screen.getByText('Catan').closest('.group');
  await click(within(card).getByRole('button', { name: 'Remove from library' }));

  await waitFor(() => expect(mockApi.delete).toHaveBeenCalledWith('/library/g1'));
  expect(toast.success).toHaveBeenCalledWith('Game removed from library');
});

test('a game can be hidden from sessions and offered again', async () => {
  renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  await click(screen.getByTestId('library-visibility-g1'));

  await waitFor(() =>
    expect(mockApi.patch).toHaveBeenCalledWith('/library/g1/visibility', null, { params: { visible: false } })
  );
  expect(toast.success).toHaveBeenCalledWith('Game hidden from sessions');
  expect(await screen.findByLabelText('Show in sessions')).toBeInTheDocument();
  expect(screen.getByTestId('library-visibility-hint')).toHaveTextContent('1 hidden.');

  await click(screen.getByTestId('library-visibility-g1'));
  await waitFor(() =>
    expect(mockApi.patch).toHaveBeenLastCalledWith('/library/g1/visibility', null, { params: { visible: true } })
  );
});

test('opening a game shows its details', async () => {
  renderWithClient(<LibraryPage />);
  await click(await screen.findByText('Catan'));

  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('Trade and build.')).toBeInTheDocument();
  expect(mockApi.get).toHaveBeenCalledWith('/boardgames/g1');
  expect(within(dialog).getByText('Dice Rolling')).toBeInTheDocument();
  expect(within(dialog).getByText('View on BGG')).toBeInTheDocument();
  await click(within(dialog).getByRole('button', { name: 'Read more' }));
  expect(within(dialog).getByRole('button', { name: 'Show less' })).toBeInTheDocument();
});

test('a single game is searched on BGG and imported', async () => {
  renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  await click(screen.getByTestId('import-bgg-btn'));
  await userEvent.type(await screen.findByTestId('bgg-search-input'), 'carc');
  await click(screen.getByTestId('bgg-search-btn'));

  expect(await screen.findByText('Carcassonne')).toBeInTheDocument();
  expect(mockApi.get).toHaveBeenCalledWith('/bgg/search?query=carc');
  await click(screen.getByTestId('import-btn-321'));

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/bgg/import/321'));
  expect(toast.success).toHaveBeenCalledWith('Game imported!');
  await waitFor(() => expect(screen.queryByText('Search BoardGameGeek')).not.toBeInTheDocument());
});

test('the collection import starts, or asks for the BGG username first', async () => {
  const { unmount } = renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  mockApi.post.mockResolvedValue({ data: { status: 'running', processed: 0, total: 0 } });
  await click(screen.getByTestId('import-collection-btn'));

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/bgg/import-collection/start'));
  expect(await screen.findByText('Import in progress...')).toBeInTheDocument();
  unmount();

  mockUser = { id: 'u-me', nickname: 'ann' };
  mockApi.post.mockClear();
  renderWithClient(<LibraryPage />);
  await screen.findByText('Catan');
  await click(screen.getByTestId('import-collection-btn'));
  expect(toast.error).toHaveBeenCalledWith('Please set your BGG username in Settings first');
  expect(mockNavigate).toHaveBeenCalledWith('/settings');
  expect(mockApi.post).not.toHaveBeenCalled();
});

test('an import in progress when the page opens is shown with its progress', async () => {
  mockImportStatus = { status: 'running', processed: 3, total: 10, imported: 0, skipped: 0, errors: 0 };
  renderWithClient(<LibraryPage />);

  expect(await screen.findByText('Import in progress...')).toBeInTheDocument();
  expect(screen.getByText('Processing 3 / 10 games…')).toBeInTheDocument();
});

test('a finished import is acknowledged and its summary shown', async () => {
  mockImportStatus = { status: 'done', processed: 5, total: 5, imported: 4, skipped: 1, errors: 0, games: ['Wingspan'] };
  mockApi.post.mockResolvedValue({ data: { ...mockImportStatus } });
  renderWithClient(<LibraryPage />);
  await click(await screen.findByTestId('import-done-btn'));

  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/bgg/import-collection/acknowledge'));
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText('Import Complete')).toBeInTheDocument();
  expect(within(dialog).getByText('Already had')).toBeInTheDocument();
  expect(within(dialog).getByText('• Wingspan')).toBeInTheDocument();
});

test('a library that fails to load says so', async () => {
  mockApi.get.mockImplementation((url) =>
    url.startsWith('/library') ? Promise.reject(new Error('boom')) : Promise.resolve({ data: { status: 'idle' } })
  );
  renderWithClient(<LibraryPage />);

  await waitFor(() => expect(toast.error).toHaveBeenCalledWith('Failed to load library'));
});
