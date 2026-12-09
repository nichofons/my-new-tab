import { describe, expect, it } from 'vitest';
import { ago, compactCount, duration, until, uptime } from './time';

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

describe('uptime', () => {
  const now = Date.parse('2026-12-08T19:05:30Z');
  it('shows minutes, then hours and minutes', () => {
    expect(uptime('2026-12-08T18:20:00Z', now)).toBe('45m');
    expect(uptime('2026-12-08T17:00:00Z', now)).toBe('2h 05m');
    expect(uptime(null, now)).toBe('');
  });
});

describe('compactCount', () => {
  it('shortens big numbers', () => {
    expect(compactCount(950)).toBe('950');
    expect(compactCount(1234)).toBe('1.2K');
    expect(compactCount(1000)).toBe('1K');
    expect(compactCount(12_345)).toBe('12K');
    expect(compactCount(1_500_000)).toBe('1.5M');
  });
});

describe('duration', () => {
  it('formats video lengths', () => {
    expect(duration(45)).toBe('0:45');
    expect(duration(725)).toBe('12:05');
    expect(duration(3723)).toBe('1:02:03');
    expect(duration(null)).toBe('');
  });
});

describe('until', () => {
  const now = Date.parse('2026-12-08T12:00:00Z');
  it('counts down to a start time', () => {
    expect(until('2026-12-08T12:25:00Z', now)).toBe('in 25 min');
    expect(until('2026-12-08T15:00:00Z', now)).toBe('in 3 h');
    expect(until('2026-12-11T12:00:00Z', now)).toBe('in 3 d');
    expect(until('2026-12-08T11:50:00Z', now)).toBe('any minute');
    expect(until(null, now)).toBe('');
  });
});
