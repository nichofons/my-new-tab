// The task list as the page sees it: the server's tasks plus changes not yet sent.
//
// Adding, ticking and deleting go through a queue kept in browser storage. Each change shows at
// once; the queue is sent in order whenever the server is reachable, so these keep working offline
// and survive closing the tab. Editing and snoozing need the server, because they're easy to retry.
import { HttpError, tasksApi, type TaskUpdate } from './api';
import { connection } from './connection.svelte';
import { load, save } from './storage';
import { applyOps, compact, remapId, type Op, type ShownTask, type Task } from './tasks';

const QUEUE_KEY = 'task-queue';

class TaskList {
  ops = $state<Op[]>([]);
  /** Last thing that went wrong, shown under the list until the next success. */
  error = $state<string | null>(null);

  tasks = $derived<ShownTask[]>(applyOps(connection.data?.widgets.tasks?.data?.tasks ?? [], this.ops));
  offline = $derived(connection.status !== 'online');

  #flushing = false;
  #loaded: Promise<void> | undefined;

  start(): Promise<void> {
    this.#loaded ??= load<Op[]>(QUEUE_KEY).then((ops) => {
      if (ops?.length) this.ops = [...ops, ...this.ops];
      connection.onOnline(() => this.flush());
      this.flush();
    });
    return this.#loaded;
  }

  add(text: string): void {
    const tempId = -Date.now() - Math.floor(Math.random() * 1000);
    this.#enqueue({ kind: 'add', tempId, text, at: Date.now() / 1000 });
  }

  complete(id: number, done: boolean): void {
    this.#enqueue({ kind: 'complete', id, done, at: Date.now() / 1000 });
  }

  remove(id: number): void {
    this.#enqueue({ kind: 'delete', id, at: Date.now() / 1000 });
  }

  /** Change a task's fields. Needs the server; returns false (with `error` set) if it isn't reachable. */
  async update(id: number, patch: TaskUpdate): Promise<boolean> {
    if (id < 0) {
      this.error = 'This task is still waiting to reach the server';
      return false;
    }
    try {
      const task = await tasksApi.update(id, patch);
      this.#upsert(task);
      this.error = null;
      return true;
    } catch (e) {
      this.error = e instanceof HttpError ? e.message : "Can't edit while the server is offline";
      if (!(e instanceof HttpError)) connection.refresh();
      return false;
    }
  }

  #enqueue(op: Op): void {
    this.ops = compact([...this.ops, op]);
    this.#persist();
    this.flush();
  }

  /** Send queued changes in order. Stops at the first one the server can't take right now. */
  async flush(): Promise<void> {
    if (this.#flushing || connection.privacy?.active) return;
    this.#flushing = true;
    try {
      while (this.ops.length) {
        const op = this.ops[0];
        try {
          await this.#send(op);
          this.error = null;
        } catch (e) {
          if (e instanceof HttpError && e.status !== 423 && e.status < 500) {
            // The server refused it for good (e.g. the task was deleted in another tab): drop it.
            this.error = e.status === 404 ? 'That task no longer exists' : e.message;
            this.ops = this.ops.slice(1);
            this.#persist();
            continue;
          }
          // Not reachable, locked by privacy mode, or a server error: keep it and try later.
          if (!(e instanceof HttpError)) connection.refresh();
          return;
        }
      }
    } finally {
      this.#flushing = false;
    }
  }

  async #send(op: Op): Promise<void> {
    if (op.kind === 'add') {
      const task = await tasksApi.quickAdd(op.text);
      // Show the server's copy and drop the op in one step, so the task doesn't flicker.
      this.#upsert(task);
      this.ops = remapId(this.ops.slice(1), op.tempId, task.id);
    } else if (op.kind === 'complete') {
      const { task, next } = await tasksApi.complete(op.id, op.done);
      this.#upsert(task);
      if (next) this.#upsert(next);
      if (!op.done) await connection.refreshTasks(); // un-ticking may have removed the next repeat
      this.ops = this.ops.slice(1);
    } else {
      await tasksApi.remove(op.id);
      connection.patchTasks((d) => ({ ...d, tasks: d.tasks.filter((t) => t.id !== op.id) }));
      this.ops = this.ops.slice(1);
    }
    this.#persist();
  }

  #upsert(task: Task): void {
    connection.patchTasks((d) => {
      const i = d.tasks.findIndex((t) => t.id === task.id);
      const tasks = [...d.tasks];
      if (i >= 0) tasks[i] = task;
      else tasks.push(task);
      return { ...d, tasks };
    });
  }

  #persist(): void {
    save<Op[]>(QUEUE_KEY, $state.snapshot(this.ops));
  }
}

export const taskList = new TaskList();
