import {
  dropdownNotifications,
  inviteAnswerLabel,
  inviteResponseErrorMessage,
  isPendingGroupInvite,
  notificationTargetPath,
} from './notifications';
import type { NotificationData } from './types';

const notif = (notification_type: string, data: NotificationData = {}) => ({ id: 'n1', notification_type, data });

describe('notificationTargetPath', () => {
  it('opens the group of a group invite response', () => {
    expect(notificationTargetPath(notif('group_invite_response', { group_id: 'g1' }))).toBe('/groups/g1');
  });

  it.each(['session_invite', 'session_cancelled', 'session_tie_break', 'session_closed'])(
    'opens the session of a %s notification, even when it also has a group',
    (type) => {
      expect(notificationTargetPath(notif(type, { session_id: 's1', group_id: 'g1' }))).toBe('/sessions/s1');
    }
  );

  it('returns null when there is nothing to open', () => {
    expect(notificationTargetPath(notif('session_closed', {}))).toBeNull();
    expect(notificationTargetPath({ id: 'n1', notification_type: 'session_closed', data: null })).toBeNull();
  });
});

describe('isPendingGroupInvite', () => {
  it('is true for a group invite without an answer', () => {
    expect(isPendingGroupInvite(notif('group_invite', { group_id: 'g1' }))).toBe(true);
  });

  it('is false once the invite has been answered', () => {
    expect(isPendingGroupInvite(notif('group_invite', { group_id: 'g1', invite_response: 'accepted' }))).toBe(false);
  });

  it.each(['group_invite_response', 'session_invite', 'session_closed'])(
    'is false for %s, which is read by clicking it',
    (type) => {
      expect(isPendingGroupInvite(notif(type, { group_id: 'g1', session_id: 's1' }))).toBe(false);
    }
  );
});

describe('dropdownNotifications', () => {
  const n = (id: string, type: string, read: boolean, data: NotificationData = { group_id: 'g1' }) => ({ id, notification_type: type, read, data });

  it('keeps unread notifications and drops read ones', () => {
    const list = [n('a', 'session_closed', false), n('b', 'session_closed', true)];
    expect(dropdownNotifications(list).map((x) => x.id)).toEqual(['a']);
  });

  it('keeps a pending group invite even when it was read (after "Mark all read")', () => {
    const list = [n('a', 'group_invite', true), n('b', 'session_closed', true)];
    expect(dropdownNotifications(list).map((x) => x.id)).toEqual(['a']);
  });

  it('drops a read invite that has been answered', () => {
    const answered = n('a', 'group_invite', true, { group_id: 'g1', invite_response: 'declined' });
    expect(dropdownNotifications([answered])).toEqual([]);
  });
});

describe('inviteAnswerLabel', () => {
  it('names the answer of an answered invite', () => {
    expect(inviteAnswerLabel(notif('group_invite', { invite_response: 'accepted' }))).toBe('Accepted');
    expect(inviteAnswerLabel(notif('group_invite', { invite_response: 'declined' }))).toBe('Declined');
  });

  it('is null for a pending invite and for other notifications', () => {
    expect(inviteAnswerLabel(notif('group_invite', { group_id: 'g1' }))).toBeNull();
    expect(inviteAnswerLabel(notif('session_closed', { invite_response: 'accepted' }))).toBeNull();
  });
});

describe('inviteResponseErrorMessage', () => {
  const err = (status: number) => ({ response: { status } });

  it('explains a 404 and a 409', () => {
    expect(inviteResponseErrorMessage(err(404))).toMatch(/no longer valid/);
    expect(inviteResponseErrorMessage(err(409))).toMatch(/already answered/);
  });

  it('falls back to a generic message, also without a response', () => {
    expect(inviteResponseErrorMessage(err(500))).toMatch(/try again/);
    expect(inviteResponseErrorMessage(new Error('network'))).toMatch(/try again/);
  });
});
