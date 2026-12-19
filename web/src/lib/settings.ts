// The settings page's side of /api/settings. Secrets are write-only: the server only says if each is set.
import type { components } from './api-types';
import { HttpError, send } from './api';

type S = components['schemas'];
export type Settings = S['Settings'];
export type SecretInfo = S['SecretInfo'];
export type Place = S['Place'];
export type PrivacyLevel = 'public' | 'redact' | 'hide';

// The server always sends every section, so the page can treat them as present.
export type Cfg = S['Config'] & {
  weather: S['WeatherConfig'] & { units: S['WeatherUnits'] };
  search: S['SearchConfig'];
  news: S['NewsConfig'];
  twitch: S['TwitchConfig'];
  youtube: S['YouTubeConfig'];
  anki: S['AnkiConfig'];
  calendar: S['CalendarConfig'] & { safeOnStream: string[]; busyOnStream: string[]; holidays: boolean };
  privacy: S['PrivacyConfig'] & { obs: S['ObsConfig'] };
};

export const settingsApi = {
  get: () => send<Settings>('GET', '/api/settings'),
  saveConfig: (config: Cfg) => send<Settings>('PUT', '/api/settings/config', config),
  saveSecrets: (values: Record<string, string>) => send<Settings>('PUT', '/api/settings/secrets', { values }),
  reorderBookmarks: (groups: S['GroupOrder'][]) => send<Settings>('PUT', '/api/settings/bookmark-order', { groups }),
  geocode: (q: string) => send<Place[]>('GET', `/api/settings/geocode?q=${encodeURIComponent(q)}`, undefined, 9000),
};

type ValidationItem = { loc: (string | number)[]; msg: string };

/** Readable lines from a 422 answer: "weather → latitude: Input should be less than or equal to 90". */
export function validationMessages(detail: unknown): string[] {
  if (typeof detail === 'string') return [detail];
  if (!Array.isArray(detail)) return [];
  return (detail as ValidationItem[]).map((d) => {
    const path = d.loc
      .filter((p) => p !== 'body')
      .map((p) => (typeof p === 'number' ? `#${p + 1}` : p))
      .join(' → ');
    return path ? `${path}: ${d.msg}` : d.msg;
  });
}

/** Save the config. Returns the new settings, or the reasons the server refused it. */
export async function saveConfig(config: Cfg): Promise<{ ok: Settings } | { errors: string[] }> {
  try {
    return { ok: await settingsApi.saveConfig(config) };
  } catch (e) {
    if (e instanceof HttpError && e.status === 422) return { errors: validationMessages(e.detail) };
    throw e;
  }
}

/** Move one item within a list, in place. Out-of-range moves do nothing. */
export function move<T>(list: T[], from: number, to: number): void {
  if (to < 0 || to >= list.length) return;
  const [item] = list.splice(from, 1);
  list.splice(to, 0, item);
}
