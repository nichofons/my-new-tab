<script lang="ts">
  // Anki settings: where AnkiConnect is, how often to sync with AnkiWeb, and which decks to count.
  import { ankiApi } from '../lib/api';
  import type { Cfg } from '../lib/settings';

  let { anki = $bindable() }: { anki: Cfg['anki'] } = $props();

  let names = $state<string[] | null>(null);
  let problem = $state('');

  async function loadDecks(): Promise<void> {
    problem = '';
    try {
      names = await ankiApi.decks();
    } catch (e) {
      problem = e instanceof Error ? e.message : String(e);
    }
  }
  loadDecks();

  const chosen = $derived(Array.isArray(anki.decks) ? anki.decks : []);
  // Names in config.json that Anki doesn't have (renamed or deleted decks), so they can be unticked.
  const choices = $derived([...(names ?? []), ...chosen.filter((c) => !names?.includes(c))]);

  function setAll(all: boolean): void {
    // "Only these" starts from the top-level decks, which is what "all" counted.
    anki.decks = all ? 'all' : (names ?? []).filter((n) => !n.includes('::'));
  }

  function toggle(name: string, on: boolean): void {
    const list = chosen.filter((c) => c !== name);
    anki.decks = on ? [...list, name] : list;
  }
</script>

<p class="help">
  Reads your due cards from Anki desktop through the
  <a href="https://ankiweb.net/shared/info/2055492159">AnkiConnect</a> add-on, so Anki needs to be running.
</p>

<label class="check"
  ><input type="checkbox" bind:checked={anki.syncBeforeRead} /> Sync with AnkiWeb first, so reviews from your phone
  count</label
>
<div class="grid fields">
  <label class="field"
    >Sync every (minutes)<input
      type="number"
      min="5"
      max="1440"
      bind:value={anki.pollMinutes}
      disabled={!anki.syncBeforeRead}
    /></label
  >
  <label class="field">AnkiConnect address<input type="text" bind:value={anki.url} /></label>
</div>

<h3>Decks</h3>
<div class="mode">
  <label class="check"
    ><input type="radio" name="anki-decks" checked={anki.decks === 'all'} onchange={() => setAll(true)} /> All decks</label
  >
  <label class="check"
    ><input
      type="radio"
      name="anki-decks"
      checked={anki.decks !== 'all'}
      onchange={() => setAll(false)}
      disabled={!names && anki.decks === 'all'}
    /> Only these</label
  >
</div>
{#if anki.decks !== 'all'}
  <div class="decks">
    {#each choices as name (name)}
      <label class="check" class:missing={names && !names.includes(name)}>
        <input type="checkbox" checked={chosen.includes(name)} onchange={(e) => toggle(name, e.currentTarget.checked)} />
        {name}{#if names && !names.includes(name)}&nbsp;(not in Anki){/if}
      </label>
    {/each}
  </div>
  <p class="help small">A subdeck is already counted in its parent, so ticking both counts it once.</p>
{/if}
{#if problem}
  <p class="warn">Couldn't list your decks: {problem}. <button class="retry" onclick={loadDecks}>Try again</button></p>
{/if}

<style>
  .fields {
    margin: 12px 0 4px;
  }

  h3 {
    margin: 18px 0 8px;
    font-size: 0.9rem;
  }

  .mode {
    display: flex;
    gap: 20px;
  }

  .decks {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin: 10px 0 0 4px;
  }

  .missing {
    color: var(--warn);
  }

  .small {
    margin-top: 8px;
  }

  .warn {
    margin: 10px 0 0;
    font-size: 0.82rem;
    color: var(--warn);
  }

  .retry {
    padding: 0;
    border: 0;
    background: none;
    color: var(--accent);
    font: inherit;
    cursor: pointer;
  }
</style>
