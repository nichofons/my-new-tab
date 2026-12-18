<script lang="ts">
  // Which calendars stay visible while you stream. The names come from the calendars themselves, so they show
  // once the server has read your secret iCal addresses.
  import { send, type Widgets } from '../lib/api';

  let { safeOnStream = $bindable() }: { safeOnStream: string[] } = $props();

  type Entry = Widgets['calendar'];
  let names = $state<string[] | null>(null);
  let setupNeeded = $state(false);
  let holidays = $state(''); // the built-in holidays calendar: public, so always shown on stream

  $effect(() => {
    send<Entry>('GET', '/api/widgets/calendar')
      .then((e) => {
        names = e.data?.calendars ?? [];
        setupNeeded = !!e.data?.setupNeeded;
        holidays = e.data?.holidays ?? '';
      })
      .catch(() => (names = []));
  });

  // Calendars listed in the setting but not read right now (renamed, removed, or failing) stay listed, so
  // nothing is dropped from the setting by accident.
  const all = $derived([...new Set([...(names ?? []), ...safeOnStream])].filter(Boolean));

  function toggle(name: string, on: boolean): void {
    safeOnStream = on ? [...safeOnStream, name] : safeOnStream.filter((n) => n !== name);
  }
</script>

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

  .muted {
    color: var(--text-muted);
    font-size: 0.8rem;
  }
</style>
