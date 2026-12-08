// Talks to the local Python server. Types come from its OpenAPI schema: run `npm run gen:types`
// (with the server running) after changing a widget's pydantic model.
import type { components } from './api-types';

export type Bootstrap = components['schemas']['Bootstrap'];
export type Widgets = Bootstrap['widgets'];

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
