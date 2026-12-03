import { gamesFromAvailableResponse, groupEditions, representativeEdition, ownersLabel } from './availableGames';
import type { AvailableGame, Owner } from './types';

describe('gamesFromAvailableResponse', () => {
  it('returns the games of a {group_size, games} response', () => {
    const games = [{ id: 'g1', canonical_name: 'G1' }, { id: 'g2', canonical_name: 'G2' }];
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

describe('groupEditions (F5-15)', () => {
  const owner = (id: string, nickname: string, is_me = false) => ({ user_id: id, nickname, is_me });
  const game = (id: string, group: string | undefined, owners: Owner[], extra: Partial<AvailableGame> = {}) => ({ id, canonical_name: id, edition_group: group, owners, ...extra });

  it('puts the editions of a game in one entry, each owner once', () => {
    const entries = groupEditions([
      game('rage-1', 'blood rage', [owner('u1', 'ann', true), owner('u2', 'marco')]),
      game('azul', 'azul', [owner('u1', 'ann', true)]),
      game('rage-2', 'blood rage', [owner('u2', 'marco'), owner('u3', 'cy')]),
    ]);

    expect(entries.map((e) => e.key)).toEqual(['blood rage', 'azul']);
    expect(entries[0].editions.map((g) => g.id)).toEqual(['rage-1', 'rage-2']);
    expect(entries[0].owners.map((o) => o.nickname)).toEqual(['ann', 'marco', 'cy']);
    expect(entries[1].editions).toHaveLength(1);
  });

  it('a game without edition group is a group of its own', () => {
    const entries = groupEditions([{ id: 'a', canonical_name: 'A' }, { id: 'b', canonical_name: 'B' }]);

    expect(entries).toHaveLength(2);
    expect(entries[0].owners).toEqual([]);
  });

  it('the representative is the chosen edition, else the first playable one', () => {
    const entry = groupEditions([
      game('big', 'g', [], { incompatible: true }),
      game('small', 'g', []),
      game('other', 'g', []),
    ])[0];

    expect(representativeEdition(entry, () => false).id).toBe('small');
    expect(representativeEdition(entry, (g) => g.id === 'other').id).toBe('other');
    expect(representativeEdition({ key: 'x', owners: [], editions: [{ id: 'x', canonical_name: 'X', incompatible: true }] }, () => false).id).toBe('x');
  });

  it('says who owns it, the user first', () => {
    expect(ownersLabel([owner('u2', 'marco'), owner('u1', 'ann', true)])).toBe('you, marco');
    expect(ownersLabel([])).toBe('');
  });
});
