// Talks to the local Python server. Types come from its OpenAPI schema: run `npm run gen:types`
// after changing a widget's pydantic model.
import type { components } from './api-types';

export type Bootstrap = components['schemas']['Bootstrap'];
export type Widgets = Bootstrap['widgets'];
export type WidgetId = keyof Widgets;
export type PrivacyInfo = components['schemas']['PrivacyInfo'];
export type ManualMode = PrivacyInfo['manual'];

export const SERVER = 'http://127.0.0.1:7777';

async function getJson<T>(path: string, timeoutMs: number): Promise<T> {
  const res = await fetch(SERVER + path, { signal: AbortSignal.timeout(timeoutMs) });
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return (await res.json()) as T;
}

export function fetchBootstrap(timeoutMs = 3000): Promise<Bootstrap> {
  return getJson<Bootstrap>('/api/bootstrap', timeoutMs);
}

export function fetchHealth(timeoutMs = 1500): Promise<components['schemas']['ServerInfo']> {
  return getJson('/api/health', timeoutMs);
}

export async function setPrivacyMode(mode: ManualMode): Promise<PrivacyInfo> {
  const res = await fetch(SERVER + '/api/privacy', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mode }),
    signal: AbortSignal.timeout(3000),
  });
  if (!res.ok) throw new Error(`/api/privacy: HTTP ${res.status}`);
  return (await res.json()) as PrivacyInfo;
}

/** Live updates pushed by the server (Server-Sent Events). The browser reconnects by itself. */
export function openEvents(onPrivacy: (info: PrivacyInfo) => void): EventSource {
  const es = new EventSource(SERVER + '/api/events');
  es.addEventListener('privacy', (e) => onPrivacy(JSON.parse((e as MessageEvent).data)));
  return es;
}
