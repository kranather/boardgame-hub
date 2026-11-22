// Response of GET /gamesessions/available-games/{group_id}:
//   { group_size: number, games: AvailableGame[] }
// The backend always sends `games` (F1-08), but a missing or null list must
// never reach the pages, which call .length / .filter / .map on it.
export const gamesFromAvailableResponse = (data) => data?.games ?? [];
