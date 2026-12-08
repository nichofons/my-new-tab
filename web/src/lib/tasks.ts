// Pure helpers for the task list: sorting tasks into sections, due-date labels, and the offline queue.
// Dates are "YYYY-MM-DD" strings and times "HH:MM:SS", as the server sends them.
import type { components } from './api-types';

export type Task = components['schemas']['Task'];
export type Repeat = NonNullable<Task['repeat']>;
/** A task as shown: `pending` means it was changed while offline and the server hasn't seen it yet. */
export type ShownTask = Task & { pending?: boolean };

// ---- dates ----

/** The local calendar date of `d` as "YYYY-MM-DD". */
export function isoDate(d: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function toDate(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d);
}

export function addDays(iso: string, n: number): string {
  const d = toDate(iso);
  d.setDate(d.getDate() + n);
  return isoDate(d);
}

/** Whole days from `a` to `b` (positive when b is later). */
export function daysBetween(a: string, b: string): number {
  return Math.round((toDate(b).getTime() - toDate(a).getTime()) / 86_400_000);
}

/** The Monday after `iso` (a week ahead if `iso` is a Monday). Matches quick-add's "next week". */
export function nextMonday(iso: string): string {
  const dow = toDate(iso).getDay(); // 0 = Sunday
  return addDays(iso, ((8 - dow) % 7) || 7);
}

// ---- labels ----

/** "15:00:00" → "3 PM", "09:30:00" → "9:30 AM" */
export function timeLabel(t: string): string {
  const h = Number(t.slice(0, 2));
  const m = t.slice(3, 5);
  const hour = h % 12 === 0 ? 12 : h % 12;
  return `${hour}${m === '00' ? '' : ':' + m} ${h < 12 ? 'AM' : 'PM'}`;
}

/** Short due label relative to `today`: "3 PM", "Tomorrow", "Fri", "Dec 20", "2 days late". */
export function dueLabel(task: Pick<Task, 'due' | 'dueTime'>, today: string): string {
  if (!task.due) return '';
  const days = daysBetween(today, task.due);
  const time = task.dueTime ? timeLabel(task.dueTime) : '';
  let day: string;
  if (days === 0) return time || 'Today';
  if (days === -1) day = 'Yesterday';
  else if (days < -1) day = `${-days} days late`;
  else if (days === 1) day = 'Tomorrow';
  else if (days < 7) day = toDate(task.due).toLocaleDateString('en-US', { weekday: 'short' });
  else {
    const d = toDate(task.due);
    day = d.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      ...(days > 300 && { year: 'numeric' }), // the year only when it isn't obvious
    });
  }
  return time && days >= 0 ? `${day} ${time}` : day;
}

export const REPEAT_LABELS: Record<Repeat, string> = {
  daily: 'Every day',
  weekdays: 'Every weekday',
  weekly: 'Every week',
  monthly: 'Every month',
  yearly: 'Every year',
};

// ---- sections ----

export type Sections = {
  overdue: ShownTask[];
  today: ShownTask[];
  upcoming: ShownTask[];
  someday: ShownTask[];
  done: ShownTask[];
};

function byDue(a: ShownTask, b: ShownTask): number {
  return (
    (a.due ?? '9999').localeCompare(b.due ?? '9999') ||
    (a.dueTime ?? '99').localeCompare(b.dueTime ?? '99') ||
    (a.priority || 9) - (b.priority || 9) || // !1 before !3 before none
    a.createdAt - b.createdAt
  );
}

/**
 * Sort tasks into the list's sections. `dayStart` (unix seconds) is local midnight: tasks ticked off
 * before it are dropped, so an offline snapshot from yesterday doesn't show yesterday's done tasks.
 */
export function sections(tasks: ShownTask[], today: string, dayStart: number): Sections {
  const s: Sections = { overdue: [], today: [], upcoming: [], someday: [], done: [] };
  for (const t of tasks) {
    if (t.done) {
      if ((t.doneAt ?? 0) >= dayStart) s.done.push(t);
    } else if (!t.due) s.someday.push(t);
    else if (t.due < today) s.overdue.push(t);
    else if (t.due === today) s.today.push(t);
    else s.upcoming.push(t);
  }
  for (const list of Object.values(s)) list.sort(byDue);
  s.done.sort((a, b) => (b.doneAt ?? 0) - (a.doneAt ?? 0));
  return s;
}

// ---- offline queue ----
//
// Adding, ticking and deleting work without the server: each change is saved as an operation, shown
// at once, and sent when the server is reachable. Tasks added offline get a temporary negative id
// until the server gives them a real one.

export type Op =
  | { kind: 'add'; tempId: number; text: string; at: number }
  | { kind: 'complete'; id: number; done: boolean; at: number }
  | { kind: 'delete'; id: number; at: number };

/** The task list as it will be once the queued operations reach the server. */
export function applyOps(tasks: Task[], ops: Op[]): ShownTask[] {
  let out: ShownTask[] = tasks.map((t) => ({ ...t }));
  for (const op of ops) {
    if (op.kind === 'add') {
      out.push({
        id: op.tempId,
        title: op.text, // the server parses dates and priority when it gets it
        notes: '',
        due: null,
        dueTime: null,
        priority: 0,
        repeat: null,
        done: false,
        doneAt: null,
        list: 'local',
        createdAt: op.at,
        updatedAt: op.at,
        pending: true,
      });
    } else if (op.kind === 'complete') {
      out = out.map((t) =>
        t.id === op.id ? { ...t, done: op.done, doneAt: op.done ? op.at : null, pending: true } : t,
      );
    } else {
      out = out.filter((t) => t.id !== op.id);
    }
  }
  return out;
}

/** After the server gave a temporary task its real id, point the later operations at it. */
export function remapId(ops: Op[], tempId: number, id: number): Op[] {
  return ops.map((op) => (op.kind !== 'add' && op.id === tempId ? { ...op, id } : op));
}

/** Drop operations that are pointless together: adding then deleting offline sends nothing. */
export function compact(ops: Op[]): Op[] {
  const deleted = new Set(ops.filter((o) => o.kind === 'delete' && o.id < 0).map((o) => (o as { id: number }).id));
  if (!deleted.size) return ops;
  return ops.filter((o) => (o.kind === 'add' ? !deleted.has(o.tempId) : !deleted.has(o.id)));
}
