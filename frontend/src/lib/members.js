// Group members are rendered from two sources: the member entry of the group
// ({ user_id, role, joined_at, preferred_color }) and the public profile of
// the user (GET /users/{id}, with the user's global preferred_color).

// Merges them. The colour chosen for the group wins; the user's global colour
// is only the fallback (F5-13), as in the backend (`available-games`).
export const mergeMemberProfile = (member, profile) => ({
  ...member,
  ...profile,
  preferred_color: member?.preferred_color || profile?.preferred_color || null,
});
