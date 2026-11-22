import { isPendingGroupInvite, notificationTargetPath } from './notifications';

const notif = (notification_type, data = {}) => ({ id: 'n1', notification_type, data });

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
