import i18n from '@/i18n';
import type { AppNotification, HttpError } from './types';

// Shared notification helpers for the header dropdown (Layout.js) and the
// history page (NotificationsHistoryPage.js).

// Where clicking a notification leads: its session if it has one, otherwise
// its group; null when there is nothing to open.
export const notificationTargetPath = (notif: AppNotification | null | undefined) => {
  if (notif?.data?.session_id) return `/sessions/${notif.data.session_id}`;
  if (notif?.data?.group_id) return `/groups/${notif.data.group_id}`;
  return null;
};

// A group invite still waiting for an answer is handled with Accept/Decline
// buttons; every other notification is read by clicking it.
export const isPendingGroupInvite = (notif: AppNotification | null | undefined) =>
  notif?.notification_type === 'group_invite' &&
  Boolean(notif.data?.group_id) &&
  !notif.data?.invite_response;

// What the header dropdown lists: unread notifications, plus group invites
// still waiting for an answer even when they were read (F5-12: "Mark all
// read" must not make an invite unreachable).
export const dropdownNotifications = (notifications: AppNotification[]) =>
  notifications.filter((n) => !n.read || isPendingGroupInvite(n));

// Label for an answered group invite; null for anything else.
export const inviteAnswerLabel = (notif: AppNotification | null | undefined) => {
  if (notif?.notification_type !== 'group_invite') return null;
  if (notif.data?.invite_response === 'accepted') return i18n.t('notifications.answerAccepted');
  if (notif.data?.invite_response === 'declined') return i18n.t('notifications.answerDeclined');
  return null;
};

// Message for a failed answer to a group invite (F5-12): the API answers 404
// when the invite or the group no longer exists and 409 when the invite was
// already answered (for example from another device).
export const inviteResponseErrorMessage = (error: unknown) => {
  const status = (error as HttpError | null | undefined)?.response?.status;
  if (status === 404) return i18n.t('notifications.errorGone');
  if (status === 409) return i18n.t('notifications.errorAlreadyAnswered');
  return i18n.t('notifications.errorGeneric');
};
