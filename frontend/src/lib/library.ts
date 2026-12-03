// Library helpers (F5-14). A game with is_visible = false is not offered when
// a session is created (backend: GET /boardgames/available-games).

import type { LibraryGame } from './types';

// A game from GET /library without the field counts as visible.
export const isGameVisible = (game: LibraryGame) => game.is_visible !== false;

export const withVisibility = <G extends LibraryGame>(games: G[], gameId: string, visible: boolean): G[] =>
  games.map((game) => (game.id === gameId ? { ...game, is_visible: visible } : game));

export const hiddenCount = (games: LibraryGame[]) => games.filter((game) => !isGameVisible(game)).length;
