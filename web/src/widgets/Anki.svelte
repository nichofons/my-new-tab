<script lang="ts">
  // Anki: cards due today, in Anki's colors, and how many you've reviewed. Click the totals to open AnkiWeb;
  // "Review now" starts a review in Anki desktop.
  import Card from '../components/Card.svelte';
  import { ankiApi, HttpError, type Widgets } from '../lib/api';

  let { entry }: { entry: Widgets['anki'] | undefined } = $props();

  const data = $derived(entry?.data);
  let problem = $state('');

  async function review(): Promise<void> {
    problem = '';
    try {
      await ankiApi.review();
    } catch (e) {
      problem = e instanceof HttpError ? e.message : "Couldn't reach the server.";
    }
  }
</script>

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
    <a class="summary" href="https://ankiweb.net/decks" title="Open AnkiWeb">
      <span class="total">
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
      </span>
    </a>
    <div class="below">
      {#if data.reviewedToday != null}<span class="today">{data.reviewedToday} reviewed today</span>{/if}
      {#if data.due}<button class="review" onclick={review}>Review now</button>{/if}
    </div>
    {#if problem}<p class="warn">{problem}</p>{/if}
    {#if data.syncError}<p class="warn">Sync failed: {data.syncError}</p>{/if}
    {#if data.unknown.length}<p class="warn">No such deck in Anki: {data.unknown.join(', ')}</p>{/if}
  {/if}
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

  .summary {
    display: block;
    margin: -6px;
    padding: 6px;
    border-radius: 10px;
    color: inherit;
    transition: background 0.12s;
  }

  .summary:hover {
    background: var(--surface-hover);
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

  .below {
    display: flex;
    align-items: baseline;
    margin-top: 2px;
  }

  .review {
    margin-left: auto;
    padding: 0;
    border: 0;
    background: none;
    color: var(--accent);
    font: inherit;
    font-size: 0.8rem;
    cursor: pointer;
  }

  .review:hover {
    text-decoration: underline;
  }

  .today {
    font-size: 0.78rem;
    color: var(--text-muted);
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
