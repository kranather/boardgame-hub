import type { AvailableGame, AvailableGamesResponse, Owner } from './types';

// Response of GET /gamesessions/available-games/{group_id}:
//   { group_size: number, games: AvailableGame[] }
// The backend always sends `games` (F1-08), but a missing or null list must
// never reach the pages, which call .length / .filter / .map on it.
export const gamesFromAvailableResponse = (data: AvailableGamesResponse | null | undefined): AvailableGame[] => data?.games ?? [];

// Editions of the same game ("Blood Rage" and "Blood Rage (Second Edition)")
// are different games in the catalogue but one choice for a group of friends
// (F5-15). The backend gives them the same `edition_group`.
//
// Returns one entry per group, in the order of the first edition of each:
//   { key, editions: [game...], owners: [owner...] }
// `owners` are the owners of all the editions, each person once. A game without
// `edition_group` is a group of its own.
export interface EditionEntry {
  key: string;
  editions: AvailableGame[];
  owners: Owner[];
}

export const groupEditions = (games: AvailableGame[]): EditionEntry[] => {
  const entries = new Map<string, EditionEntry>();
  for (const game of games) {
    const key = game.edition_group || `game:${game.id}`;
    if (!entries.has(key)) entries.set(key, { key, editions: [], owners: [] });
    const entry = entries.get(key)!;
    entry.editions.push(game);
    for (const owner of game.owners ?? []) {
      if (!entry.owners.some((o) => o.user_id === owner.user_id)) entry.owners.push(owner);
    }
  }
  return [...entries.values()];
};

// The edition that stands for the group: the one already chosen, else the first
// the group can play (the editions come sorted: compatible first).
export const representativeEdition = (entry: EditionEntry, isChosen: (game: AvailableGame) => boolean) =>
  entry.editions.find(isChosen) ?? entry.editions.find((g) => !g.incompatible) ?? entry.editions[0];

// "you, Marco": who owns it, the current user first
export const ownersLabel = (owners: Owner[]) => {
  const names = [...owners]
    .sort((a, b) => Number(b.is_me) - Number(a.is_me))
    .map((o) => (o.is_me ? 'you' : o.nickname));
  return names.join(', ');
};
