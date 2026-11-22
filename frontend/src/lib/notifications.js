// Shared notification helpers for the header dropdown (Layout.js) and the
// history page (NotificationsHistoryPage.js).

// Where clicking a notification leads: its session if it has one, otherwise
// its group; null when there is nothing to open.
export const notificationTargetPath = (notif) => {
  if (notif?.data?.session_id) return `/sessions/${notif.data.session_id}`;
  if (notif?.data?.group_id) return `/groups/${notif.data.group_id}`;
  return null;
};

// A group invite still waiting for an answer is handled with Accept/Decline
// buttons; every other notification is read by clicking it.
export const isPendingGroupInvite = (notif) =>
  notif?.notification_type === 'group_invite' &&
  Boolean(notif.data?.group_id) &&
  !notif.data?.invite_response;
