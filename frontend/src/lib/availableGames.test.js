import { gamesFromAvailableResponse } from './availableGames';

describe('gamesFromAvailableResponse', () => {
  it('returns the games of a {group_size, games} response', () => {
    const games = [{ id: 'g1' }, { id: 'g2' }];
    expect(gamesFromAvailableResponse({ group_size: 3, games })).toBe(games);
  });

  it('returns an empty list for a group without games', () => {
    expect(gamesFromAvailableResponse({ group_size: 3, games: [] })).toEqual([]);
  });

  it.each([
    ['games missing', { group_size: 3 }],
    ['games null', { group_size: 3, games: null }],
    ['empty body', undefined],
    ['null body', null],
  ])('never returns a non-list (%s)', (_label, data) => {
    expect(gamesFromAvailableResponse(data)).toEqual([]);
  });
});
