// Library helpers (F5-14). A game with is_visible = false is not offered when
// a session is created (backend: GET /boardgames/available-games).

// A game from GET /library without the field counts as visible.
export const isGameVisible = (game) => game.is_visible !== false;

export const withVisibility = (games, gameId, visible) =>
  games.map((game) => (game.id === gameId ? { ...game, is_visible: visible } : game));

export const hiddenCount = (games) => games.filter((game) => !isGameVisible(game)).length;
