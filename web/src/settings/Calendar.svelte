<script lang="ts">
  // Your calendars, added one at a time by their secret iCal address and removed with ×, and which of them stay
  // visible while you stream. Addresses are write-only: the page only ever sees the calendars' names.
  import { HttpError, send, type Widgets } from '../lib/api';

  let { safeOnStream = $bindable() }: { safeOnStream: string[] } = $props();

  type Entry = Widgets['calendar'];
  let names = $state<string[] | null>(null);
  let setupNeeded = $state(false);
  let holidays = $state(''); // the built-in holidays calendar: public, so always shown on stream

  type Source = { name: string; failed: boolean };
  let sources = $state<Source[] | null>(null);
  let address = $state('');
  let busy = $state(false);
  let problem = $state('');

  function loadNames(): void {
    send<Entry>('GET', '/api/widgets/calendar')
      .then((e) => {
        names = e.data?.calendars ?? [];
        setupNeeded = !!e.data?.setupNeeded;
        holidays = e.data?.holidays ?? '';
      })
      .catch(() => (names = []));
  }

  $effect(() => {
    loadNames();
    send<Source[]>('GET', '/api/settings/calendars')
      .then((s) => (sources = s))
      .catch(() => (sources = []));
  });

  // Adding reads the calendar straight away (so its name shows), which can take a few seconds.
  async function change(method: 'POST' | 'DELETE', path: string, body?: unknown): Promise<boolean> {
    busy = true;
    problem = '';
    try {
      sources = await send<Source[]>(method, path, body, 30_000);
      loadNames();
      return true;
    } catch (e) {
      problem = e instanceof HttpError ? e.message : "Couldn't reach the server";
      return false;
    } finally {
      busy = false;
    }
  }

  async function add(e: SubmitEvent): Promise<void> {
    e.preventDefault();
    if (await change('POST', '/api/settings/calendars', { url: address.trim() })) address = '';
  }

  function remove(i: number, name: string): void {
    if (confirm(`Remove ${name}? You can add it again with its address.`)) change('DELETE', `/api/settings/calendars/${i}`);
  }

  // Calendars listed in the setting but not read right now (renamed, removed, or failing) stay listed, so
  // nothing is dropped from the setting by accident.
  const all = $derived([...new Set([...(names ?? []), ...safeOnStream])].filter(Boolean));

  function toggle(name: string, on: boolean): void {
    safeOnStream = on ? [...safeOnStream, name] : safeOnStream.filter((n) => n !== name);
  }
</script>

<h3>Your calendars</h3>
{#if sources === null}
  <p class="help">Loading…</p>
{:else}
  {#if sources.length}
    <ul class="sources">
      {#each sources as s, i (i + s.name)}
        <li>
          <span>{s.name}</span>
          {#if s.failed}<span class="muted">· couldn't be read</span>{/if}
          <button type="button" class="x" title="Remove {s.name}" aria-label="Remove {s.name}" disabled={busy} onclick={() => remove(i, s.name)}>×</button>
        </li>
      {/each}
    </ul>
  {/if}
  <form class="add" onsubmit={add}>
    <input type="password" autocomplete="off" spellcheck="false" placeholder="Paste a secret iCal address" bind:value={address} />
    <button class="btn small primary" disabled={busy || !address.trim()}>{busy ? 'Reading…' : 'Add'}</button>
  </form>
  {#if problem}<p class="problem">{problem}</p>{/if}
{/if}

<h3>While you stream</h3>
{#if names === null}
  <p class="help">Loading your calendars…</p>
{:else if setupNeeded && !all.length}
  <p class="help">Your calendars appear here once you've added a secret iCal address.</p>
{:else}
  <p class="help">Ticked calendars stay on the strip while you're live. The others are hidden: their events and names never leave the server.</p>
  <div class="list">
    {#each all as name (name)}
      <label class="check">
        {#if name === holidays}
          <input type="checkbox" checked disabled />
          {name} <span class="muted">· public, always shown</span>
        {:else}
          <input type="checkbox" checked={safeOnStream.includes(name)} onchange={(e) => toggle(name, e.currentTarget.checked)} />
          {name}
        {/if}
        {#if names && !names.includes(name)}<span class="muted">· not read right now</span>{/if}
      </label>
    {/each}
  </div>
{/if}

<style>
  h3 {
    margin: 16px 0 4px;
    font-size: 0.85rem;
  }

  .list {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 8px;
  }

  .sources {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin: 8px 0;
    padding: 0;
    list-style: none;
  }

  .sources li {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .x {
    margin-left: auto;
    width: 24px;
    height: 24px;
    border: none;
    border-radius: 6px;
    background: none;
    color: var(--text-muted);
    font-size: 1.1rem;
    line-height: 1;
    cursor: pointer;
  }

  .x:hover:not(:disabled) {
    background: var(--surface-hover);
    color: var(--text);
  }

  .add {
    display: flex;
    gap: 8px;
    margin-top: 8px;
  }

  .add input {
    flex: 1;
    min-width: 0;
  }

  .problem {
    margin: 6px 0 0;
    font-size: 0.8rem;
    color: var(--warn);
  }

  .muted {
    color: var(--text-muted);
    font-size: 0.8rem;
  }
</style>
