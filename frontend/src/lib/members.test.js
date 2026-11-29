import { mergeMemberProfile } from './members';

const member = { user_id: 'u1', role: 'member', preferred_color: '#111111' };

describe('mergeMemberProfile', () => {
  it('keeps the colour chosen for the group over the global one', () => {
    const merged = mergeMemberProfile(member, { nickname: 'ann', preferred_color: '#999999' });
    expect(merged.preferred_color).toBe('#111111');
  });

  it('falls back to the global colour when the group has none', () => {
    const merged = mergeMemberProfile(
      { ...member, preferred_color: null },
      { nickname: 'ann', preferred_color: '#999999' }
    );
    expect(merged.preferred_color).toBe('#999999');
  });

  it('is null when neither has a colour', () => {
    expect(mergeMemberProfile({ ...member, preferred_color: undefined }, { nickname: 'ann' }).preferred_color).toBeNull();
  });

  it('keeps the fields of both sources', () => {
    const merged = mergeMemberProfile(member, { nickname: 'ann', display_name: 'Ann' });
    expect(merged).toMatchObject({ user_id: 'u1', role: 'member', nickname: 'ann', display_name: 'Ann' });
  });
});
