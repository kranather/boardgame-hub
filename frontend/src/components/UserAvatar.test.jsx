// A member's photo, or the initial when it is missing or does not load (GH-8).
import { fireEvent, render, screen } from '@testing-library/react';
import { UserAvatar } from './UserAvatar';

const PHOTO = 'https://lh3.googleusercontent.com/a/photo=s96-c';

test('shows the photo without sending the Referer', () => {
  render(<UserAvatar url={PHOTO} name="ann" color="red" />);

  const img = screen.getByTestId('user-avatar-photo');
  expect(img).toHaveAttribute('src', PHOTO);
  expect(img).toHaveAttribute('referrerpolicy', 'no-referrer');
});

test('shows the initial when there is no photo', () => {
  render(<UserAvatar url={null} name="ann" color="red" />);

  expect(screen.getByTestId('user-avatar-initial')).toHaveTextContent('A');
});

test('shows the initial when the photo does not load', () => {
  render(<UserAvatar url={PHOTO} name="bob" color="red" />);

  fireEvent.error(screen.getByTestId('user-avatar-photo'));

  expect(screen.queryByTestId('user-avatar-photo')).not.toBeInTheDocument();
  expect(screen.getByTestId('user-avatar-initial')).toHaveTextContent('B');
});

test('tries again when the photo address changes', () => {
  const { rerender } = render(<UserAvatar url={PHOTO} name="bob" color="red" />);
  fireEvent.error(screen.getByTestId('user-avatar-photo'));

  rerender(<UserAvatar url={`${PHOTO}&new`} name="bob" color="red" />);

  expect(screen.getByTestId('user-avatar-photo')).toHaveAttribute('src', `${PHOTO}&new`);
});

test('without a name the initial is a question mark', () => {
  render(<UserAvatar name={null} color="red" />);

  expect(screen.getByTestId('user-avatar-initial')).toHaveTextContent('?');
});
