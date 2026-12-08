<script lang="ts">
  // One-line task entry: "dentist fri 3pm !1". While you type, shows what the server understood.
  import { tasksApi, type ParsedTask } from '../lib/api';
  import { REPEAT_LABELS, dueLabel } from '../lib/tasks';

  let {
    today,
    offline,
    onadd,
  }: { today: string; offline: boolean; onadd: (text: string) => void } = $props();

  let text = $state('');
  let preview = $state<ParsedTask | null>(null);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let asked = 0;

  function oninput(): void {
    clearTimeout(timer);
    const value = text.trim();
    if (!value || offline) {
      preview = null;
      return;
    }
    timer = setTimeout(async () => {
      const n = ++asked;
      try {
        const p = await tasksApi.parse(value);
        if (n === asked && text.trim() === value) preview = p;
      } catch {
        if (n === asked) preview = null;
      }
    }, 200);
  }

  function onkeydown(e: KeyboardEvent): void {
    if (e.key === 'Enter' && text.trim()) {
      onadd(text.trim());
      text = '';
      preview = null;
      clearTimeout(timer);
      asked++;
    } else if (e.key === 'Escape') {
      text = '';
      preview = null;
    }
  }

  const understood = $derived(
    preview && (preview.due || preview.priority || preview.repeat || preview.title !== text.trim()) ? preview : null,
  );
</script>

<div class="quick">
  <input
    type="text"
    bind:value={text}
    {oninput}
    {onkeydown}
    placeholder="Add a task… e.g. dentist fri 3pm !1"
    aria-label="Add a task"
    maxlength="500"
    spellcheck="false"
    autocomplete="off"
  />
  {#if text.trim() && offline}
    <p class="hint">Offline: it'll be added when the server is back.</p>
  {:else if understood}
    <p class="hint" aria-live="polite">
      <span class="title">{understood.title}</span>
      {#if understood.due}<span class="chip">{dueLabel(understood, today)}</span>{/if}
      {#if understood.repeat}<span class="chip">↻ {REPEAT_LABELS[understood.repeat]}</span>{/if}
      {#if understood.priority}<span class="chip p{understood.priority}">!{understood.priority}</span>{/if}
    </p>
  {/if}
</div>

<style>
  .quick {
    margin-bottom: 10px;
  }

  input {
    width: 100%;
    padding: 9px 12px;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 10px;
    color: var(--text);
    font: inherit;
    outline: none;
  }

  input:focus {
    border-color: color-mix(in srgb, var(--accent) 60%, var(--border));
  }

  input::placeholder {
    color: var(--text-muted);
    opacity: 0.8;
  }

  .hint {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    margin: 6px 2px 0;
    font-size: 0.8rem;
    color: var(--text-muted);
  }

  .title {
    color: var(--text);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    max-width: 100%;
  }

  .chip {
    padding: 1px 7px;
    border-radius: 999px;
    background: var(--surface-hover);
    white-space: nowrap;
  }

  .p1 {
    color: var(--p1);
  }
  .p2 {
    color: var(--p2);
  }
  .p3 {
    color: var(--p3);
  }
</style>
