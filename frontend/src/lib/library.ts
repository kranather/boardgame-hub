// Library helpers (F5-14). A game with is_visible = false is not offered when
// a session is created (backend: GET /boardgames/available-games).

import type { LibraryGame } from './types';

// what the helpers need of a game
type Visible = Pick<LibraryGame, 'id' | 'is_visible'>;

// A game from GET /library without the field counts as visible.
export const isGameVisible = (game: Visible) => game.is_visible !== false;

export const withVisibility = <G extends Visible>(games: G[], gameId: string, visible: boolean): G[] =>
  games.map((game) => (game.id === gameId ? { ...game, is_visible: visible } : game));

export const hiddenCount = (games: Visible[]) => games.filter((game) => !isGameVisible(game)).length;

// The picture for small lists (session wizard and detail, expansions): the
// BGG thumbnail, which is a few KB, or the full image for games imported
// before it was stored (GH-12).
export const listImage = (game: { thumbnail_url?: string | null; image_url?: string | null }) =>
  game.thumbnail_url || game.image_url || null;
