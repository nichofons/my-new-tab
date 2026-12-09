<script lang="ts">
  // Anki: cards due today in Anki's colors, per deck. Clicking a deck opens it in Anki desktop.
  import Card from '../components/Card.svelte';
  import { ankiApi, type Widgets } from '../lib/api';
  import { connection } from '../lib/connection.svelte';
  import { ago } from '../lib/time';

  let { entry }: { entry: Widgets['anki'] | undefined } = $props();

  const data = $derived(entry?.data);
  const synced = $derived(data?.syncedAt ? Date.parse(data.syncedAt) / 1000 : null);

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(t);
  });

  let syncing = $state(false);
  let problem = $state('');

  async function syncNow() {
    syncing = true;
    problem = '';
    try {
      await ankiApi.sync();
      await connection.refresh();
    } catch (e) {
      problem = e instanceof Error ? e.message : String(e);
    } finally {
      syncing = false;
    }
  }

  async function open(deckId: number) {
    problem = '';
    try {
      await ankiApi.open(deckId);
    } catch (e) {
      problem = e instanceof Error ? e.message : String(e);
    }
  }
</script>

{#snippet counts(d: { new: number; learn: number; review: number })}
  <span class="counts">
    <span class="n" class:zero={!d.new}>{d.new}</span>
    <span class="l" class:zero={!d.learn}>{d.learn}</span>
    <span class="r" class:zero={!d.review}>{d.review}</span>
  </span>
{/snippet}

<!-- Before the first good read there's nothing to be stale, so the error is explained in the body instead. -->
<Card title="Anki" updatedAt={entry?.updatedAt} error={data ? entry?.error : null}>
  {#if !data}
    {#if entry?.error}
      <p class="empty">
        {entry.error}. Open Anki desktop; if it's already open, install the
        <a class="inline" href="https://ankiweb.net/shared/info/2055492159">AnkiConnect</a> add-on.
      </p>
    {:else}
      <p class="empty">Loading…</p>
    {/if}
  {:else}
    <div class="total">
      {#if data.due}
        <span class="big">{data.due}</span>
        <span class="label">due</span>
        <span class="split">
          <span class="n">{data.new} new</span>
          <span class="l">{data.learn} learning</span>
          <span class="r">{data.review} review</span>
        </span>
      {:else}
        <span class="done">All caught up</span>
      {/if}
    </div>
    {#if data.reviewedToday != null}
      <p class="today">{data.reviewedToday} reviewed today</p>
    {/if}

    {#if data.decks.length}
      <ul class="decks">
        {#each data.decks as d (d.id)}
          <li>
            <button class:idle={!d.due} onclick={() => open(d.id)} title="Open {d.name} in Anki">
              <span class="name">{d.name}</span>
              {@render counts(d)}
            </button>
          </li>
        {/each}
      </ul>
    {/if}

    <div class="foot">
      <span>
        {#if syncing}Syncing with AnkiWeb…{:else if data.syncWaiting}Sync waits until you leave the review in Anki{:else if synced}Synced {ago(synced, now)}{:else}Not synced yet{/if}
      </span>
      <button class="link" onclick={syncNow} disabled={syncing}>Sync now</button>
      <a class="link" href="https://ankiweb.net/decks">AnkiWeb</a>
    </div>
    {#if data.syncError}<p class="warn">Sync failed: {data.syncError}</p>{/if}
    {#if data.unknown.length}<p class="warn">No such deck in Anki: {data.unknown.join(', ')}</p>{/if}
  {/if}
  {#if problem}<p class="warn">{problem}</p>{/if}
</Card>

<style>
  .n {
    color: var(--anki-new);
  }

  .l {
    color: var(--anki-learn);
  }

  .r {
    color: var(--anki-review);
  }

  .total {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 4px 8px;
  }

  .big {
    font-size: 2.2rem;
    font-weight: 600;
    line-height: 1.1;
  }

  .label {
    color: var(--text-muted);
  }

  .split {
    display: flex;
    gap: 10px;
    margin-left: auto;
    font-size: 0.8rem;
  }

  .done {
    font-size: 1.1rem;
    color: var(--ok);
  }

  .today {
    margin: 2px 0 0;
    font-size: 0.78rem;
    color: var(--text-muted);
  }

  ul {
    margin: 12px 0 0;
    padding: 0;
    list-style: none;
  }

  .decks button {
    display: flex;
    align-items: center;
    gap: 12px;
    width: calc(100% + 12px);
    margin: 0 -6px;
    padding: 6px;
    border: 0;
    border-radius: 8px;
    background: none;
    color: var(--text);
    font: inherit;
    font-size: 0.88rem;
    text-align: left;
    cursor: pointer;
  }

  .decks button:hover {
    background: var(--surface-hover);
  }

  .decks button.idle .name {
    color: var(--text-muted);
  }

  .name {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .counts {
    display: flex;
    gap: 4px;
    font-variant-numeric: tabular-nums;
  }

  .counts span {
    min-width: 2.2em;
    text-align: right;
  }

  .counts .zero {
    color: var(--text-muted);
    opacity: 0.5;
  }

  .foot {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 12px;
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .foot span {
    flex: 1;
  }

  .link {
    padding: 0;
    border: 0;
    background: none;
    color: var(--accent);
    font: inherit;
    cursor: pointer;
  }

  .link:disabled {
    opacity: 0.5;
    cursor: default;
  }

  .empty {
    margin: 6px 0;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .inline {
    color: var(--accent);
  }

  .warn {
    margin: 8px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
