import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { toast } from 'sonner';
import { ManualAddDialog } from './ManualAddDialog';

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

// The dialog is not shown in the library (open decision Q7) but is kept ready.
test('adds a game by hand with the numbers and lists parsed', async () => {
  const post = vi.fn().mockResolvedValue({ data: {} });
  const onAdded = vi.fn();
  render(<ManualAddDialog api={() => ({ post })} onAdded={onAdded} />);

  await userEvent.click(screen.getByTestId('add-game-btn'));
  await userEvent.type(await screen.findByTestId('game-name-input'), 'Catan');
  await userEvent.type(screen.getByLabelText('Min Players'), '3');
  await userEvent.type(screen.getByLabelText('Categories (comma-separated)'), 'Strategy, ,Family');
  await userEvent.click(screen.getByTestId('add-game-submit-btn'));

  await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
  expect(post.mock.calls[0][0]).toBe('/boardgames');
  expect(post.mock.calls[0][1]).toMatchObject({
    canonical_name: 'Catan',
    min_players: 3,
    max_players: null,
    categories: ['Strategy', 'Family'],
    genres: [],
  });
  expect(toast.success).toHaveBeenCalledWith('Game added!');
  expect(onAdded).toHaveBeenCalled();
});
