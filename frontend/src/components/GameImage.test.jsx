// The picture of a game in the library grid (GH-12): thumbnail at once, full
// image lazily on top of it.
import { fireEvent, render, screen } from '@testing-library/react';
import { GameImage } from './GameImage';

const THUMB = 'https://cf.geekdo-images.com/x__thumb/pic1.jpg';
const FULL = 'https://cf.geekdo-images.com/x__original/pic1.jpg';

test('shows the thumbnail at once and the full image only when it has loaded', () => {
  render(<GameImage thumbnail={THUMB} image={FULL} alt="Catan" />);

  expect(screen.getByTestId('game-image-thumbnail')).toHaveAttribute('src', THUMB);
  const full = screen.getByAltText('Catan');
  expect(full).toHaveAttribute('src', FULL);
  expect(full).toHaveAttribute('loading', 'lazy');
  expect(full).toHaveClass('opacity-0');

  fireEvent.load(full);

  expect(full).toHaveClass('opacity-100');
});

test('without a thumbnail the full image is shown as before, lazily', () => {
  render(<GameImage image={FULL} alt="Catan" />);

  expect(screen.queryByTestId('game-image-thumbnail')).not.toBeInTheDocument();
  const full = screen.getByAltText('Catan');
  expect(full).toHaveClass('opacity-100');
  expect(full).toHaveAttribute('loading', 'lazy');
});

test('with only a thumbnail it is the picture', () => {
  render(<GameImage thumbnail={THUMB} alt="Catan" />);

  expect(screen.queryByTestId('game-image-thumbnail')).not.toBeInTheDocument();
  const only = screen.getByAltText('Catan');
  expect(only).toHaveAttribute('src', THUMB);
  expect(only).toHaveClass('opacity-100');
});
