import { describe, expect, it } from 'vitest';
import { actionFor } from './shortcuts';

const key = (k: string, extra: Partial<KeyboardEvent> = {}) =>
  actionFor({ key: k, ctrlKey: false, metaKey: false, altKey: false, target: null, ...extra });

describe('actionFor', () => {
  it('maps plain keys', () => {
    expect(key('t')).toBe('task');
    expect(key('/')).toBe('search');
    expect(key('E')).toBe('arrange');
    expect(key('r')).toBe('refresh');
    expect(key('s')).toBe('settings');
    expect(key('?')).toBe('help');
    expect(key('3')).toEqual({ bookmark: 3 });
    expect(key('0')).toBeNull();
    expect(key('x')).toBeNull();
  });

  it('leaves browser shortcuts and typing alone', () => {
    expect(key('t', { ctrlKey: true })).toBeNull();
    expect(key('r', { metaKey: true })).toBeNull();
    const input = { tagName: 'INPUT', isContentEditable: false } as unknown as EventTarget;
    expect(key('t', { target: input })).toBeNull();
    expect(key('Escape', { target: input })).toBe('escape');
  });
});
