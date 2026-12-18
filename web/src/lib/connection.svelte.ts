// Connection to the local server, with offline mode and live privacy updates.
//
// 1. Draw the last saved snapshot immediately (no waiting on the network).
// 2. Ask the server for fresh data; save it as the new snapshot.
// 3. If the server doesn't answer: show "offline", keep the snapshot on screen, retry every few seconds.
// 4. Listen for privacy changes pushed by the server. When privacy mode turns on, private data is wiped
//    from the screen and the snapshot at once, then the server's redacted data is fetched.
import {
  fetchBootstrap,
  openEvents,
  setPrivacyMode,
  tasksApi,
  type Bootstrap,
  type LayoutItem,
  type ManualMode,
  type PrivacyInfo,
  type TasksData,
  type WidgetId,
  type Widgets,
} from './api';

type WidgetData<K extends WidgetId> = NonNullable<Widgets[K]['data']>;
import { stripPrivate } from './privacy';
import { PROFILE_KEY } from './profile';
import { load, save } from './storage';

const SNAPSHOT_KEY = 'bootstrap-snapshot';
const RETRY_MS = 5_000; // while offline
const REFRESH_MS = 60_000; // while online and the tab is visible

export type Status = 'connecting' | 'online' | 'offline';

type Snapshot = { data: Bootstrap; receivedAt: number };

class Connection {
  status = $state<Status>('connecting');
  data = $state<Bootstrap | null>(null);
  /** When `data` last came from the server (unix seconds), as opposed to from the snapshot. */
  receivedAt = $state<number | null>(null);

  privacy = $derived<PrivacyInfo | null>(this.data?.privacy ?? null);

  #timer: ReturnType<typeof setTimeout> | undefined;
  #events: EventSource | undefined;
  #seq = 0;
  #onlineListeners: (() => void)[] = [];

  async start(): Promise<void> {
    const snapshot = await load<Snapshot>(SNAPSHOT_KEY);
    if (snapshot && !this.data) {
      // The snapshot keeps the privacy state it was saved with: if you were live when the server
      // was last reachable, the page stays private until the server says otherwise.
      this.data = snapshot.data;
      this.receivedAt = snapshot.receivedAt;
    }
    // This profile's mode was changed (on the settings page): start over with what the new mode may show.
    window.addEventListener('storage', (e) => {
      if (e.key === PROFILE_KEY) location.reload();
    });
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') this.refresh();
    });
    this.#events = openEvents(
      (info) => this.#onPrivacy(info),
      () => this.refreshTasks(),
      () => this.refresh(),
      () => this.refresh(),
    );
    await this.refresh();
  }

  async refresh(): Promise<void> {
    clearTimeout(this.#timer);
    const seq = ++this.#seq;
    try {
      const data = await fetchBootstrap();
      // A newer refresh started meanwhile (e.g. privacy just turned on): this response may hold
      // data from before the change, so drop it rather than put private data back on screen.
      if (seq !== this.#seq) return;
      this.data = data;
      this.receivedAt = Date.now() / 1000;
      const wasOnline = this.status === 'online';
      this.status = 'online';
      this.#saveSnapshot();
      if (!wasOnline) for (const fn of this.#onlineListeners) fn();
    } catch {
      if (seq !== this.#seq) return;
      this.status = 'offline';
    }
    if (document.visibilityState === 'visible') {
      this.#timer = setTimeout(() => this.refresh(), this.status === 'online' ? REFRESH_MS : RETRY_MS);
    }
  }

  /** Call `fn` each time the server becomes reachable (after being offline, or on first contact). */
  onOnline(fn: () => void): void {
    this.#onlineListeners.push(fn);
  }

  /** Fetch only the task list (after a "tasks" event), without reloading every widget. */
  async refreshTasks(): Promise<void> {
    if (!this.data || this.privacy?.active) return;
    const seq = this.#seq; // a full refresh or privacy change meanwhile makes this answer stale
    try {
      const tasks = await tasksApi.list();
      if (seq === this.#seq && !this.privacy?.active) this.patchTasks(() => tasks);
    } catch {
      // Offline or locked: the full refresh deals with it.
    }
  }

  /** Change the task list on screen (and in the snapshot) right away, e.g. with the server's reply. */
  patchTasks(fn: (current: TasksData) => TasksData): void {
    this.patchWidget('tasks', fn);
  }

  /** Change one widget's data on screen (and in the snapshot) without asking the server. */
  patchWidget<K extends WidgetId>(id: K, fn: (current: WidgetData<K>) => WidgetData<K>): void {
    const entry = this.data?.widgets[id];
    if (!this.data || !entry?.data || entry.hidden) return;
    this.data.widgets[id] = { ...entry, data: fn($state.snapshot(entry.data) as WidgetData<K>) } as Widgets[K];
    this.#saveSnapshot();
  }

  /** Show a new card layout for `cols` columns right away (null: back to automatic). Saving is the caller's job. */
  patchLayout(cols: number, items: LayoutItem[] | null): void {
    if (!this.data) return;
    const layout = { ...this.data.layout };
    if (items) layout[String(cols)] = items;
    else delete layout[String(cols)];
    this.data = { ...this.data, layout };
    this.#saveSnapshot();
  }

  async setManual(mode: ManualMode): Promise<void> {
    const info = await setPrivacyMode(mode);
    this.#onPrivacy(info);
  }

  #onPrivacy(info: PrivacyInfo): void {
    const wasActive = this.data?.privacy?.active ?? false; // snapshots from before 1b have no privacy
    if (!this.data) return; // nothing on screen yet; the next bootstrap carries the state
    if (info.active && !wasActive) {
      // Wipe first, fetch second: nothing personal stays visible while the redacted data loads.
      this.data = stripPrivate($state.snapshot(this.data), info);
      this.#saveSnapshot();
      this.refresh();
    } else if (info.active !== wasActive) {
      this.data = { ...this.data, privacy: info };
      this.refresh(); // privacy turned off: fetch the full data
    } else {
      this.data = { ...this.data, privacy: info }; // e.g. OBS connected, reason changed
    }
  }

  #saveSnapshot(): void {
    if (this.data && this.receivedAt) {
      save<Snapshot>(SNAPSHOT_KEY, { data: $state.snapshot(this.data), receivedAt: this.receivedAt });
    }
  }
}

export const connection = new Connection();
