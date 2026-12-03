import { toMember } from './members';

const person = { user_id: 'u1', role: 'member', nickname: 'ann', avatar_url: 'https://img/a.png' };

describe('toMember', () => {
  it('draws with the colour the API resolved for the group', () => {
    expect(toMember({ ...person, color: '#222222', preferred_color: '#111111' }).preferred_color).toBe('#222222');
  });

  it('falls back to the colour of the group entry when the API sent no resolved one', () => {
    expect(toMember({ ...person, preferred_color: '#111111' }).preferred_color).toBe('#111111');
  });

  it('is null when there is no colour at all', () => {
    expect(toMember(person).preferred_color).toBeNull();
  });

  it('keeps every field of the person', () => {
    expect(toMember({ ...person, color: '#222222' })).toMatchObject({
      user_id: 'u1', role: 'member', nickname: 'ann', avatar_url: 'https://img/a.png',
    });
  });

  it('shows a user that no longer exists as "unknown"', () => {
    expect(toMember({ user_id: 'u2', nickname: null }).nickname).toBe('unknown');
  });
});
