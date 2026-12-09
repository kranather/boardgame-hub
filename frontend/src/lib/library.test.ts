import { hiddenCount, isGameVisible, listImage, withVisibility } from './library';

const games = [
  { id: 'a', is_visible: true },
  { id: 'b', is_visible: false },
  { id: 'c' },
];

describe('library visibility helpers', () => {
  it('treats a missing field as visible', () => {
    expect(games.map(isGameVisible)).toEqual([true, false, true]);
  });

  it('changes only the game asked, without touching the list', () => {
    const next = withVisibility(games, 'a', false);

    expect(next.map((g) => g.is_visible)).toEqual([false, false, undefined]);
    expect(games[0].is_visible).toBe(true);
  });

  it('counts the hidden games', () => {
    expect(hiddenCount(games)).toBe(1);
    expect(hiddenCount(withVisibility(games, 'c', false))).toBe(2);
  });
});

describe('listImage (GH-12)', () => {
  it('prefers the BGG thumbnail', () => {
    expect(listImage({ thumbnail_url: 'thumb', image_url: 'full' })).toBe('thumb');
  });
  it('falls back to the full image for games imported before', () => {
    expect(listImage({ thumbnail_url: null, image_url: 'full' })).toBe('full');
  });
  it('is null without pictures', () => {
    expect(listImage({})).toBeNull();
  });
});
