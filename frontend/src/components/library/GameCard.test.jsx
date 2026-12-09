// The remove button of a library card (GH-10): on touch screens there is no
// hover, so it must be visible without it.
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { GameCard } from './GameCard';

const GAME = { id: 'g1', canonical_name: 'Catan', is_visible: true };

const renderCard = (onRemove = vi.fn()) => {
  render(<GameCard game={GAME} index={0} onRemove={onRemove} onToggleVisibility={vi.fn()} onSelect={vi.fn()} />);
  return screen.getByRole('button', { name: 'Remove from library' });
};

test('the remove button has a name and calls onRemove', async () => {
  const onRemove = vi.fn();
  await userEvent.click(renderCard(onRemove));
  expect(onRemove).toHaveBeenCalledTimes(1);
});

test('the remove button shows on hover with a mouse and always without one', () => {
  const button = renderCard();
  expect(button).toHaveClass('opacity-0', 'group-hover:opacity-100', '[@media(hover:none)]:opacity-100');
});

test('the remove button shows when it gets the keyboard focus', () => {
  expect(renderCard()).toHaveClass('focus-visible:opacity-100');
});
