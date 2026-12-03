// Members of a group and participants of a session come from the API with
// their profile already in them (F4-08, used here since F5-06):
//   { user_id, ..., nickname, avatar_url, color }
// `color` is the colour chosen for the group, else the user's global one. No
// GET /users/{id} per person.

// The shape the pages draw from: `preferred_color` is the colour to draw
// (the group's, else the global one: F5-13), and a user who no longer exists
// shows as "unknown".
import type { Person } from './types';

export const toMember = <P extends Person>(person: P): Omit<P, 'nickname' | 'preferred_color'> & { nickname: string; preferred_color: string | null } => ({
  ...person,
  nickname: person?.nickname || 'unknown',
  preferred_color: person?.color || person?.preferred_color || null,
});
