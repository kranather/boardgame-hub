// "Clear library" in Settings (GH-9), with the real confirmation dialog and a
// fake API.
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { toast } from 'sonner';
import { renderWithClient } from '../test-utils';
import { ClearLibraryCard } from './ClearLibraryCard';

const mockApi = { delete: vi.fn() };
const mockAuth = { api: () => mockApi };
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => mockAuth }));
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

beforeEach(() => {
  vi.clearAllMocks();
});

const openDialog = async () => {
  renderWithClient(<ClearLibraryCard />);
  await userEvent.click(screen.getByRole('button', { name: 'Clear library' }));
  const dialog = await screen.findByRole('alertdialog');
  expect(within(dialog).getByText('Are you sure?')).toBeInTheDocument();
  return dialog;
};

test('"Yes" clears the library and says how many games were removed', async () => {
  mockApi.delete.mockResolvedValue({ data: { deleted: 3 } });
  const dialog = await openDialog();

  await userEvent.click(within(dialog).getByRole('button', { name: 'Yes' }));

  await waitFor(() => expect(mockApi.delete).toHaveBeenCalledWith('/library/'));
  await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Removed 3 games from your library'));
});

test('"No" closes the dialog and changes nothing', async () => {
  const dialog = await openDialog();

  await userEvent.click(within(dialog).getByRole('button', { name: 'No' }));

  await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument());
  expect(mockApi.delete).not.toHaveBeenCalled();
});

test('a running import is explained instead of the server message', async () => {
  mockApi.delete.mockRejectedValue({ response: { status: 409, data: { detail: 'Import in progress' } } });
  const dialog = await openDialog();

  await userEvent.click(within(dialog).getByRole('button', { name: 'Yes' }));

  await waitFor(() => expect(toast.error).toHaveBeenCalledWith(
    'A BoardGameGeek import is running: wait for it to finish, then try again.'
  ));
  expect(toast.success).not.toHaveBeenCalled();
});
