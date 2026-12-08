// Connection to the local server, with offline mode.
//
// 1. Draw the last saved snapshot immediately (no waiting on the network).
// 2. Ask the server for fresh data; save it as the new snapshot.
// 3. If the server doesn't answer: show "offline", keep the snapshot on screen, retry every few seconds.
import { fetchBootstrap, type Bootstrap } from './api';
import { load, save } from './storage';

const SNAPSHOT_KEY = 'bootstrap-snapshot';
const RETRY_MS = 5_000; // while offline
const REFRESH_MS = 60_000; // while online and the tab is visible

export type Status = 'connecting' | 'online' | 'offline';

class Connection {
  status = $state<Status>('connecting');
  data = $state<Bootstrap | null>(null);
  /** When `data` last came from the server (unix seconds), as opposed to from the snapshot. */
  receivedAt = $state<number | null>(null);

  #timer: ReturnType<typeof setTimeout> | undefined;

  async start(): Promise<void> {
    const snapshot = await load<{ data: Bootstrap; receivedAt: number }>(SNAPSHOT_KEY);
    if (snapshot && !this.data) {
      this.data = snapshot.data;
      this.receivedAt = snapshot.receivedAt;
    }
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') this.refresh();
    });
    await this.refresh();
  }

  async refresh(): Promise<void> {
    clearTimeout(this.#timer);
    try {
      const data = await fetchBootstrap();
      this.data = data;
      this.receivedAt = Date.now() / 1000;
      this.status = 'online';
      save(SNAPSHOT_KEY, { data: $state.snapshot(this.data), receivedAt: this.receivedAt });
    } catch {
      this.status = 'offline';
    }
    if (document.visibilityState === 'visible') {
      this.#timer = setTimeout(() => this.refresh(), this.status === 'online' ? REFRESH_MS : RETRY_MS);
    }
  }
}

export const connection = new Connection();
