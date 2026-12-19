<script lang="ts">
  // Your calendars, added one at a time by their secret iCal address and removed with ×, and which of them stay
  // visible while you stream. Addresses are write-only: the page only ever sees the calendars' names.
  import { HttpError, send, type Widgets } from '../lib/api';

  let { safeOnStream = $bindable(), busyOnStream = $bindable([]) }: { safeOnStream: string[]; busyOnStream: string[] } =
    $props();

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
  const all = $derived([...new Set([...(names ?? []), ...safeOnStream, ...busyOnStream])].filter(Boolean));

  type Mode = 'hidden' | 'busy' | 'shown';
  const modeOf = (name: string): Mode =>
    safeOnStream.includes(name) ? 'shown' : busyOnStream.includes(name) ? 'busy' : 'hidden';

  function setMode(name: string, mode: Mode): void {
    safeOnStream = safeOnStream.filter((n) => n !== name);
    busyOnStream = busyOnStream.filter((n) => n !== name);
    if (mode === 'shown') safeOnStream = [...safeOnStream, name];
    if (mode === 'busy') busyOnStream = [...busyOnStream, name];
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
  <p class="help">
    What each calendar shows while you're live. <b>Shown</b>: everything. <b>Busy only</b>: a "Busy" block at the event's
    time, without its title or place. <b>Hidden</b>: nothing. The calendars' names never go on stream unless shown.
  </p>
  <div class="list">
    {#each all as name (name)}
      <div class="mode">
        <span>
          {name}
          {#if name === holidays}<span class="muted">· public</span>{/if}
          {#if names && !names.includes(name)}<span class="muted">· not read right now</span>{/if}
        </span>
        {#if name === holidays}
          <select disabled><option>Shown</option></select>
        {:else}
          <select aria-label="{name} while you stream" value={modeOf(name)} onchange={(e) => setMode(name, e.currentTarget.value as Mode)}>
            <option value="hidden">Hidden</option>
            <option value="busy">Busy only</option>
            <option value="shown">Shown</option>
          </select>
        {/if}
      </div>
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

  .mode {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }

  .mode > span {
    flex: 1;
    min-width: 0;
  }

  .mode select {
    flex: none;
    width: auto;
    min-width: 9em;
  }

  .muted {
    color: var(--text-muted);
    font-size: 0.8rem;
  }
</style>
