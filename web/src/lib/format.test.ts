import { describe, expect, it } from 'vitest';
import { clockLabel, dayLabel, hourLabel } from './format';

describe('format', () => {
  it('labels hours', () => {
    expect(hourLabel('2026-12-08T00:00')).toBe('12 AM');
    expect(hourLabel('2026-12-08T09:00')).toBe('9 AM');
    expect(hourLabel('2026-12-08T12:00')).toBe('12 PM');
    expect(hourLabel('2026-12-08T17:00')).toBe('5 PM');
  });

  it('labels clock times', () => {
    expect(clockLabel('2026-12-08T07:41')).toBe('7:41 AM');
    expect(clockLabel('2026-12-08T16:19')).toBe('4:19 PM');
  });

  it('reads local time from zone-aware ISO strings', () => {
    // The server sends times with seconds and the location's offset appended.
    expect(hourLabel('2026-12-08T17:00:00-08:00')).toBe('5 PM');
    expect(clockLabel('2026-12-08T07:44:00-08:00')).toBe('7:44 AM');
  });

  it('labels days', () => {
    expect(dayLabel('2026-12-08', '2026-12-08')).toBe('Today');
    expect(dayLabel('2026-12-09', '2026-12-08')).toBe('Wed');
  });
});
