<script lang="ts">
  // Local task list: quick add, overdue / today / upcoming / someday, done today.
  import { onDestroy } from 'svelte';
  import Card from '../components/Card.svelte';
  import QuickAdd from '../components/QuickAdd.svelte';
  import TaskRow from '../components/TaskRow.svelte';
  import type { Widgets } from '../lib/api';
  import { connection } from '../lib/connection.svelte';
  import { taskList } from '../lib/tasklist.svelte';
  import { isoDate, sections, type ShownTask } from '../lib/tasks';

  let { entry }: { entry: Widgets['tasks'] | undefined } = $props();

  // Today by this PC's clock, rechecked every minute so the sections roll over at midnight.
  let now = $state(new Date());
  const tick = setInterval(() => (now = new Date()), 60_000);
  const today = $derived(isoDate(now));
  const dayStart = $derived(new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() / 1000);

  // Deleting waits a few seconds so it can be undone.
  let deleting = $state<{ task: ShownTask; timer: ReturnType<typeof setTimeout> } | null>(null);
  let showDone = $state(false);

  const shown = $derived(taskList.tasks.filter((t) => t.id !== deleting?.task.id));
  const s = $derived(sections(shown, today, dayStart));
  const openCount = $derived(s.overdue.length + s.today.length);

  $effect(() => {
    taskList.start();
  });
  // Back online, or privacy mode just ended (this widget mounts again): send anything queued.
  $effect(() => {
    if (connection.status === 'online') taskList.flush();
  });

  function remove(task: ShownTask): void {
    commitDelete();
    deleting = { task, timer: setTimeout(commitDelete, 8000) };
  }

  function commitDelete(): void {
    if (!deleting) return;
    clearTimeout(deleting.timer);
    taskList.remove(deleting.task.id);
    deleting = null;
  }

  function undo(): void {
    if (deleting) clearTimeout(deleting.timer);
    deleting = null;
  }

  // Leaving the page (or privacy mode hiding this widget) finishes a pending delete.
  const onhide = () => document.visibilityState === 'hidden' && commitDelete();
  document.addEventListener('visibilitychange', onhide);
  onDestroy(() => {
    clearInterval(tick);
    document.removeEventListener('visibilitychange', onhide);
    commitDelete();
  });

  const groups = $derived([
    { key: 'overdue', name: 'Overdue', tasks: s.overdue },
    { key: 'today', name: 'Today', tasks: s.today },
    { key: 'upcoming', name: 'Upcoming', tasks: s.upcoming },
    { key: 'someday', name: 'No date', tasks: s.someday },
  ]);
  const empty = $derived(groups.every((g) => !g.tasks.length));
</script>

<Card title={openCount ? `Tasks · ${openCount} today` : 'Tasks'} updatedAt={entry?.updatedAt} error={entry?.error}>
  <QuickAdd {today} offline={taskList.offline} onadd={(text) => taskList.add(text)} />

  {#if empty}
    <p class="empty">{s.done.length ? 'All done for today.' : 'Nothing to do. Add something above.'}</p>
  {/if}

  {#each groups as g (g.key)}
    {#if g.tasks.length}
      <h3 class:late={g.key === 'overdue'}>{g.name}</h3>
      <ul>
        {#each g.tasks as task (task.id)}
          <TaskRow
            {task}
            {today}
            overdue={g.key === 'overdue'}
            ontoggle={() => taskList.complete(task.id, !task.done)}
            onsave={(patch) => taskList.update(task.id, patch)}
            ondelete={() => remove(task)}
          />
        {/each}
      </ul>
    {/if}
  {/each}

  {#if s.done.length}
    <button class="done-toggle" onclick={() => (showDone = !showDone)} aria-expanded={showDone}>
      {showDone ? '▾' : '▸'} Done today ({s.done.length})
    </button>
    {#if showDone}
      <ul>
        {#each s.done as task (task.id)}
          <TaskRow
            {task}
            {today}
            ontoggle={() => taskList.complete(task.id, false)}
            onsave={(patch) => taskList.update(task.id, patch)}
            ondelete={() => remove(task)}
          />
        {/each}
      </ul>
    {/if}
  {/if}

  {#if deleting}
    <p class="toast" role="status">
      Deleted “{deleting.task.title}”
      <button onclick={undo}>Undo</button>
    </p>
  {:else if taskList.error}
    <p class="toast warn" role="status">
      {taskList.error}
      <button onclick={() => (taskList.error = null)} aria-label="Dismiss">✕</button>
    </p>
  {/if}
  {#if taskList.ops.length && taskList.offline}
    <p class="queued">{taskList.ops.length} change{taskList.ops.length === 1 ? '' : 's'} waiting for the server</p>
  {/if}
</Card>

<style>
  ul {
    margin: 0;
    padding: 0;
  }

  h3 {
    margin: 12px 0 2px;
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--text-muted);
  }

  h3.late {
    color: var(--p1);
  }

  .empty {
    margin: 14px 0 6px;
    color: var(--text-muted);
    font-size: 0.9rem;
    text-align: center;
  }

  .done-toggle {
    margin-top: 12px;
    padding: 2px 0;
    background: none;
    border: none;
    color: var(--text-muted);
    font: inherit;
    font-size: 0.8rem;
    cursor: pointer;
  }

  .done-toggle:hover {
    color: var(--text);
  }

  .toast {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin: 12px 0 0;
    padding: 7px 10px;
    border-radius: 8px;
    background: var(--surface-hover);
    font-size: 0.82rem;
  }

  .toast.warn {
    color: var(--warn);
  }

  .toast button {
    flex: none;
    background: none;
    border: none;
    color: var(--accent);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }

  .queued {
    margin: 10px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
