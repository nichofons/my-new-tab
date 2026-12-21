// Talks to the local Python server. Types come from its OpenAPI schema: run `npm run gen:types`
// after changing a widget's pydantic model.
import type { components } from './api-types';
import { profileHeaders, profileMode } from './profile';

export type Bootstrap = components['schemas']['Bootstrap'];
export type Widgets = Bootstrap['widgets'];
export type WidgetId = keyof Widgets;
export type PrivacyInfo = components['schemas']['PrivacyInfo'];
export type ManualMode = PrivacyInfo['manual'];

export const SERVER = 'http://127.0.0.1:7777';

async function getJson<T>(path: string, timeoutMs: number): Promise<T> {
  const res = await fetch(SERVER + path, { headers: profileHeaders(), signal: AbortSignal.timeout(timeoutMs) });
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
    headers: { 'Content-Type': 'application/json', ...profileHeaders() },
    body: JSON.stringify({ mode }),
    signal: AbortSignal.timeout(3000),
  });
  if (!res.ok) throw new Error(`/api/privacy: HTTP ${res.status}`);
  return (await res.json()) as PrivacyInfo;
}

/** Live updates pushed by the server (Server-Sent Events). The browser reconnects by itself. */
export function openEvents(
  onPrivacy: (info: PrivacyInfo) => void,
  onTasks: () => void,
  onConfig: () => void = () => {},
  onLayout: () => void = () => {},
): EventSource {
  const mode = profileMode();
  const es = new EventSource(SERVER + '/api/events' + (mode === 'auto' ? '' : `?profile=${mode}`));
  es.addEventListener('privacy', (e) => onPrivacy(JSON.parse((e as MessageEvent).data)));
  es.addEventListener('tasks', () => onTasks()); // carries no data: fetch the list
  es.addEventListener('config', () => onConfig()); // settings saved: reload everything
  es.addEventListener('layout', () => onLayout()); // cards rearranged in another tab
  return es;
}

// ---- tasks ----

type S = components['schemas'];
export type TasksData = S['TasksData'];
export type ParsedTask = S['ParsedTask'];
export type TaskUpdate = S['TaskUpdate'];
export type CompleteResult = S['CompleteResult'];
type Task = S['Task'];

/** The server answered, but with an error (as opposed to not answering at all). */
export class HttpError extends Error {
  constructor(
    public status: number,
    message: string,
    /** The server's `detail`, e.g. the list of validation problems on a 422. */
    public detail: unknown = null,
  ) {
    super(message);
  }
}

export async function send<T>(method: string, path: string, body?: unknown, timeoutMs = 3000): Promise<T> {
  const res = await fetch(SERVER + path, {
    method,
    headers: body === undefined ? profileHeaders() : { 'Content-Type': 'application/json', ...profileHeaders() },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (!res.ok) {
    const detail = await res.json().then((j) => j?.detail).catch(() => null);
    throw new HttpError(res.status, typeof detail === 'string' ? detail : `${path}: HTTP ${res.status}`, detail);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export type NewsData = S['NewsData'];
export type Story = S['Story'];

export function markNewsRead(ids: string[], read = true): Promise<void> {
  return send<void>('POST', '/api/news/read', { ids, read });
}

export const tasksApi = {
  list: () => send<TasksData>('GET', '/api/tasks'),
  parse: (text: string) => send<ParsedTask>('GET', '/api/tasks/parse?text=' + encodeURIComponent(text), undefined, 1500),
  quickAdd: (text: string) => send<Task>('POST', '/api/tasks/quick', { text }),
  update: (id: number, patch: TaskUpdate) => send<Task>('PATCH', `/api/tasks/${id}`, patch),
  complete: (id: number, done: boolean) => send<CompleteResult>('POST', `/api/tasks/${id}/complete`, { done }),
  remove: (id: number) => send<void>('DELETE', `/api/tasks/${id}`),
};

export type TwitchData = S['TwitchData'];
export type TwitchChannel = S['TwitchChannel'];
export type YouTubeData = S['YouTubeData'];
export type YouTubeVideo = S['YouTubeVideo'];

export type AnkiData = S['AnkiData'];

export type ReviewState = components['schemas']['ReviewState'];
export type ReviewCard = components['schemas']['ReviewCard'];

export const ankiApi = {
  // A sync with AnkiWeb can take a while.
  sync: () => send<void>('POST', '/api/anki/sync', undefined, 100_000),
  open: (deckId: number) => send<void>('POST', '/api/anki/open', { deckId }, 5000),
  decks: () => send<string[]>('GET', '/api/anki/decks', undefined, 5000),
  review: () => send<ReviewState>('GET', '/api/anki/review', undefined, 8000),
  startReview: (deck: string) => send<ReviewState>('POST', '/api/anki/review/start', { deck }, 10_000),
  answer: (cardId: number, ease: number) => send<ReviewState>('POST', '/api/anki/review/answer', { cardId, ease }, 10_000),
  showAnswer: (cardId: number) => send<void>('POST', '/api/anki/review/show', { cardId }, 5000),
  replay: () => send<void>('POST', '/api/anki/review/replay', undefined, 5000),
  stopReview: () => send<void>('POST', '/api/anki/review/stop', undefined, 5000),
};

export type BookmarkGroup = S['Group'];
export type LayoutItem = S['LayoutItem'];

export const layoutApi = {
  save: (cols: number, items: LayoutItem[]) => send<void>('PUT', `/api/layout/${cols}`, { items }),
  reset: (cols: number) => send<void>('DELETE', `/api/layout/${cols}`),
};
