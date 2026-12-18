import { beforeEach, describe, expect, it } from 'vitest';
import { profileHeaders, profileMode, setProfileMode } from './profile';

const store = new Map<string, string>();
beforeEach(() => {
  store.clear();
  globalThis.localStorage = {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
  } as Storage;
});

describe('profile mode', () => {
  it('is automatic until set, and sends no header then', () => {
    expect(profileMode()).toBe('auto');
    expect(profileHeaders()).toEqual({});
  });

  it('remembers stream and everyday, and sends them to the server', async () => {
    await setProfileMode('stream');
    expect(profileMode()).toBe('stream');
    expect(profileHeaders()).toEqual({ 'X-Profile': 'stream' });
    await setProfileMode('everyday');
    expect(profileHeaders()).toEqual({ 'X-Profile': 'everyday' });
    await setProfileMode('auto');
    expect(store.has('profile-mode')).toBe(false);
  });

  it('drops the offline copy when the mode changes', async () => {
    store.set('bootstrap-snapshot', JSON.stringify({ data: 'private things' }));
    await setProfileMode('stream');
    expect(store.get('bootstrap-snapshot')).toBe('null');
  });

  it('treats anything unexpected as automatic', () => {
    store.set('profile-mode', 'sneaky');
    expect(profileMode()).toBe('auto');
  });
});
