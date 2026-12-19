// Data for a tablet tile: this client's widgets from /api/client, refreshed every minute, within 10 s of
// privacy mode switching, and whenever the tile is shown again. The token comes from the page address (?token=) and goes on every request.
import type { Widgets } from '../lib/api';
import type { components } from '../lib/api-types';

// The server sends only this client's widgets, each shaped like the new tab's own.
export type ClientData = Omit<components['schemas']['ClientBootstrap'], 'widgets'> & { widgets: Partial<Widgets> };

export const token = new URLSearchParams(location.search).get('token') ?? '';

/** A server path (an avatar, a thumbnail) with the token added. */
export function withToken(path: string | null | undefined): string | undefined {
  if (!path) return undefined;
  return path + (path.includes('?') ? '&' : '?') + 'token=' + encodeURIComponent(token);
}

export const client = $state<{ data: ClientData | null; error: string; offline: boolean }>({
  data: null,
  error: '',
  offline: false,
});

async function load() {
  try {
    const res = await fetch(withToken('/api/client')!, { signal: AbortSignal.timeout(8000) });
    if (!res.ok) {
      client.error = res.status === 401 ? 'Token missing or wrong' : `Server said ${res.status}`;
      return;
    }
    client.data = await res.json();
    lastActive = client.data!.privacy.active;
    client.error = '';
    client.offline = false;
  } catch {
    client.offline = true;
  }
}

// No event stream: a browser opens at most 6 connections to one server, and each tile's stream held one open.
// After switching Touch Portal pages the old streams were still open, so the new tiles' requests queued
// forever. Short requests instead: privacy state every 10 s (tiny), everything every minute.
let lastActive: boolean | null = null;

async function checkPrivacy() {
  if (document.hidden) return;
  try {
    const res = await fetch(withToken('/api/privacy')!, { signal: AbortSignal.timeout(5000) });
    if (!res.ok) return;
    const { active } = await res.json();
    if (lastActive !== null && active !== lastActive) load();
    lastActive = active;
  } catch {
    client.offline = true;
  }
}

export function start() {
  load();
  setInterval(() => !document.hidden && load(), 60_000);
  setInterval(checkPrivacy, 10_000);
  document.addEventListener('visibilitychange', () => !document.hidden && load());
}
