import { describe, expect, it } from 'vitest';
import { ago } from './time';

describe('ago', () => {
  const now = 1_000_000_000_000; // ms
  const t = now / 1000;

  it('handles missing timestamps', () => expect(ago(null, now)).toBe('never'));
  it('says just now under a minute', () => expect(ago(t - 30, now)).toBe('just now'));
  it('counts minutes', () => expect(ago(t - 5 * 60, now)).toBe('5 min ago'));
  it('counts hours', () => expect(ago(t - 3 * 3600, now)).toBe('3 h ago'));
  it('counts days', () => expect(ago(t - 2 * 86400, now)).toBe('2 d ago'));
  it('never goes negative', () => expect(ago(t + 100, now)).toBe('just now'));
});
