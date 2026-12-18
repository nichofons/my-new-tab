import { describe, expect, it } from 'vitest';
import type { Bootstrap, PrivacyInfo } from './api';
import { nextManualMode, stripPrivate } from './privacy';

const info = (over: Partial<PrivacyInfo> = {}): PrivacyInfo => ({
  active: false,
  reason: 'off',
  manual: 'auto',
  profile: 'auto',
  obs: { enabled: true, connected: true, streaming: false, recording: null, virtualcam: null, error: null },
  showIndicator: true,
  hiddenWidgets: 'placeholder',
  ...over,
});

describe('stripPrivate', () => {
  it('drops data of every non-public widget', () => {
    const boot = {
      server: { version: '1', time: 0 },
      privacy: info(),
      widgets: {
        weather: { data: { location: 'Seattle' }, updatedAt: 1, error: null, privacy: 'redact', hidden: false },
        bookmarks: { data: { groups: [] }, updatedAt: 1, error: 'x', privacy: 'public', hidden: false },
      },
    } as unknown as Bootstrap;

    const out = stripPrivate(boot, info({ active: true, reason: 'obs-live' }));
    expect(out.widgets.weather).toMatchObject({ data: null, hidden: true, error: null });
    expect(out.widgets.bookmarks.data).toEqual({ groups: [] });
    expect(out.privacy.active).toBe(true);
    expect(JSON.stringify(out)).not.toContain('Seattle');
    // the input is left untouched
    expect((boot.widgets.weather.data as { location: string }).location).toBe('Seattle');
  });
});

describe('nextManualMode', () => {
  it('turns it on when off', () => expect(nextManualMode(info())).toBe('on'));
  it('goes back to auto from manual on', () =>
    expect(nextManualMode(info({ active: true, reason: 'manual-on', manual: 'on' }))).toBe('auto'));
  it('forces off while OBS is live', () =>
    expect(nextManualMode(info({ active: true, reason: 'obs-live' }))).toBe('off'));
  it('goes back to auto from manual off', () =>
    expect(nextManualMode(info({ reason: 'manual-off', manual: 'off' }))).toBe('auto'));
});
