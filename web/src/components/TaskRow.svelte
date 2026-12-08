<script lang="ts">
  // One task: tick box, title, due label, and (on hover or focus) snooze / edit / delete.
  import type { TaskUpdate } from '../lib/api';
  import { REPEAT_LABELS, addDays, dueLabel, nextMonday, type Repeat, type ShownTask } from '../lib/tasks';

  let {
    task,
    today,
    overdue = false,
    ontoggle,
    onsave,
    ondelete,
  }: {
    task: ShownTask;
    today: string;
    overdue?: boolean;
    ontoggle: () => void;
    onsave: (patch: TaskUpdate) => Promise<boolean>;
    ondelete: () => void;
  } = $props();

  let editing = $state(false);
  let snoozing = $state(false);
  let row = $state<HTMLLIElement>();

  // The snooze menu closes on Escape or a click anywhere outside this row.
  $effect(() => {
    if (!snoozing) return;
    const close = (e: Event) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !row?.contains(e.target as Node)) snoozing = false;
    };
    document.addEventListener('pointerdown', close);
    document.addEventListener('keydown', close);
    return () => {
      document.removeEventListener('pointerdown', close);
      document.removeEventListener('keydown', close);
    };
  });
  let form = $state({ title: '', due: '', dueTime: '', priority: 0, repeat: '' });

  function startEdit(): void {
    if (task.done) return;
    form = {
      title: task.title,
      due: task.due ?? '',
      dueTime: task.dueTime?.slice(0, 5) ?? '',
      priority: task.priority,
      repeat: task.repeat ?? '',
    };
    snoozing = false;
    editing = true;
  }

  async function save(): Promise<void> {
    const title = form.title.trim();
    if (!title) return;
    const ok = await onsave({
      title,
      due: form.due || null,
      dueTime: form.due && form.dueTime ? form.dueTime : null,
      priority: Number(form.priority) as 0 | 1 | 2 | 3,
      repeat: (form.due && form.repeat ? form.repeat : null) as Repeat | null,
    });
    if (ok) editing = false;
  }

  function onformkey(e: KeyboardEvent): void {
    if (e.key === 'Enter') save();
    else if (e.key === 'Escape') editing = false;
  }

  async function snooze(due: string): Promise<void> {
    snoozing = false;
    await onsave({ due });
  }

  function focusOnMount(node: HTMLInputElement): void {
    node.focus();
    node.select();
  }

  const label = $derived(dueLabel(task, today));
</script>

{#if editing}
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
  <li class="edit" onkeydown={onformkey}>
    <input class="title-input" bind:value={form.title} maxlength="500" aria-label="Title" use:focusOnMount />
    <div class="fields">
      <input type="date" bind:value={form.due} aria-label="Due date" />
      <input type="time" bind:value={form.dueTime} aria-label="Due time" disabled={!form.due} />
      <select bind:value={form.priority} aria-label="Priority">
        <option value={0}>No priority</option>
        <option value={1}>!1 High</option>
        <option value={2}>!2 Medium</option>
        <option value={3}>!3 Low</option>
      </select>
      <select bind:value={form.repeat} aria-label="Repeat" disabled={!form.due}>
        <option value="">No repeat</option>
        {#each Object.entries(REPEAT_LABELS) as [value, text] (value)}
          <option {value}>{text}</option>
        {/each}
      </select>
    </div>
    <div class="buttons">
      <button class="primary" onclick={save}>Save</button>
      <button onclick={() => (editing = false)}>Cancel</button>
    </div>
  </li>
{:else}
  <li class="row" class:done={task.done} class:pending={task.pending} bind:this={row}>
    <button
      class="tick p{task.priority}"
      class:checked={task.done}
      onclick={ontoggle}
      aria-label={task.done ? `Mark "${task.title}" not done` : `Mark "${task.title}" done`}
    >
      {#if task.done}
        <svg viewBox="0 0 16 16" width="11" height="11" aria-hidden="true">
          <path d="M3 8.5l3.2 3L13 4.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      {/if}
    </button>

    <button class="title" ondblclick={startEdit} onkeydown={(e) => e.key === 'Enter' && startEdit()} title={task.done ? task.title : 'Double-click to edit'}>
      {task.title}
    </button>

    <span class="meta">
      {#if task.pending}<span class="waiting" title="Waiting for the server">⋯</span>{/if}
      {#if task.repeat}<span class="repeat" title={REPEAT_LABELS[task.repeat]}>↻</span>{/if}
      {#if label && !task.done}<span class="due" class:late={overdue}>{label}</span>{/if}
    </span>

    {#if !task.done}
      <span class="actions">
        <button class="icon" onclick={() => (snoozing = !snoozing)} aria-label="Snooze" title="Snooze" aria-expanded={snoozing}>
          <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
            <circle cx="8" cy="9" r="5.2" fill="none" stroke="currentColor" stroke-width="1.5" />
            <path d="M8 6.5V9l1.8 1.2M2.5 3.5l2-1.5M13.5 3.5l-2-1.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
          </svg>
        </button>
        <button class="icon" onclick={startEdit} aria-label="Edit" title="Edit">
          <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
            <path d="M10.5 2.5l3 3L6 13H3v-3z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" />
          </svg>
        </button>
      </span>
    {/if}
    <span class="actions" class:always={task.done}>
      <button class="icon" onclick={ondelete} aria-label="Delete" title="Delete">
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
          <path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.7 8.5h5.6l.7-8.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>
    </span>

    {#if snoozing}
      <div class="snooze" role="menu">
        <button role="menuitem" onclick={() => snooze(addDays(today, 1))}>Tomorrow</button>
        <button role="menuitem" onclick={() => snooze(addDays(today, 2))}>In 2 days</button>
        <button role="menuitem" onclick={() => snooze(nextMonday(today))}>Next week</button>
      </div>
    {/if}
  </li>
{/if}

<style>
  li {
    list-style: none;
  }

  .row {
    position: relative;
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 34px;
    padding: 3px 6px;
    margin: 0 -6px;
    border-radius: 8px;
  }

  .row:hover,
  .row:focus-within {
    background: var(--surface-hover);
  }

  button {
    font: inherit;
    color: inherit;
    background: none;
    border: none;
    padding: 0;
    cursor: pointer;
  }

  .tick {
    flex: none;
    display: grid;
    place-items: center;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    border: 1.5px solid var(--text-muted);
    color: var(--bg);
  }

  .tick.p1 {
    border-color: var(--p1);
  }
  .tick.p2 {
    border-color: var(--p2);
  }
  .tick.p3 {
    border-color: var(--p3);
  }

  .tick:hover {
    background: color-mix(in srgb, var(--text-muted) 25%, transparent);
  }

  .tick.checked {
    background: var(--text-muted);
    border-color: var(--text-muted);
  }

  .title {
    flex: 1;
    min-width: 0;
    text-align: left;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    cursor: default;
  }

  .done .title {
    color: var(--text-muted);
    text-decoration: line-through;
  }

  .pending .title {
    opacity: 0.75;
  }

  .meta {
    flex: none;
    display: flex;
    gap: 6px;
    font-size: 0.8rem;
    color: var(--text-muted);
  }

  .due.late {
    color: var(--p1);
  }

  .actions {
    flex: none;
    display: none;
    gap: 2px;
  }

  .row:hover .actions,
  .row:focus-within .actions,
  .actions.always {
    display: flex;
  }

  .icon {
    display: grid;
    place-items: center;
    width: 24px;
    height: 24px;
    border-radius: 6px;
    color: var(--text-muted);
  }

  .icon:hover {
    color: var(--text);
    background: var(--border);
  }

  .snooze {
    position: absolute;
    right: 0;
    top: 100%;
    z-index: 2;
    display: flex;
    flex-direction: column;
    min-width: 130px;
    padding: 4px;
    background: var(--surface-hover);
    border: 1px solid var(--border);
    border-radius: 10px;
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.4);
  }

  .snooze button {
    padding: 6px 10px;
    border-radius: 6px;
    text-align: left;
    font-size: 0.85rem;
  }

  .snooze button:hover {
    background: var(--border);
  }

  .edit {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 10px;
    margin: 4px -6px;
    background: var(--surface-hover);
    border-radius: 10px;
  }

  .edit input,
  .edit select {
    padding: 6px 8px;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    color: var(--text);
    font: inherit;
    font-size: 0.85rem;
    color-scheme: dark;
  }

  .edit :disabled {
    opacity: 0.45;
  }

  .title-input {
    font-size: 0.95rem !important;
  }

  .fields {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .buttons {
    display: flex;
    gap: 6px;
  }

  .buttons button {
    padding: 5px 14px;
    border-radius: 8px;
    background: var(--border);
    font-size: 0.85rem;
  }

  .buttons .primary {
    background: var(--accent);
    color: var(--bg);
    font-weight: 600;
  }
</style>
