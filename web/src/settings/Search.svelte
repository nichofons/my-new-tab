<script lang="ts">
  // The header search bar: which engine plain searches use, and your own !bangs.
  import type { Cfg } from '../lib/settings';
  import { BUILT_IN_BANGS, ENGINES, type Engine } from '../lib/search';

  let { search = $bindable() }: { search: Cfg['search'] } = $props();

  // Bangs are an object in config.json; edited as rows here, keeping their order while a name is retyped.
  const rows = $derived(Object.entries(search.bangs));
  let key = $state('');
  let url = $state('');

  function setRow(i: number, k: string, u: string): void {
    const next = rows.map((r) => [...r]);
    next[i] = [k, u];
    search.bangs = Object.fromEntries(next);
  }

  function remove(i: number): void {
    search.bangs = Object.fromEntries(rows.filter((_, j) => j !== i));
  }

  function add(): void {
    const k = key.trim().replace(/^!/, '').toLowerCase();
    if (!k || !url.trim()) return;
    search.bangs = { ...search.bangs, [k]: url.trim() };
    key = url = '';
  }
</script>

<label class="field engine"
  >Search with
  <select bind:value={search.engine}>
    {#each Object.entries(ENGINES) as [id, e] (id)}<option value={id as Engine}>{e.name}</option>{/each}
  </select>
</label>

<h3>Your bangs</h3>
<p class="help">
  Start or end a search with <code>!name</code> to search another site, e.g. <code>!jp 猫</code>. Put
  <code>%s</code> in the URL where the search goes; a URL without it just opens. Yours replace a built-in one with the
  same name.
</p>
{#each rows as [k, u], i (i)}
  <div class="rowline bang">
    <input type="text" value={k} aria-label="Bang {i + 1} name" oninput={(e) => setRow(i, e.currentTarget.value, u)} />
    <input type="text" value={u} aria-label="Bang {i + 1} URL" oninput={(e) => setRow(i, k, e.currentTarget.value)} />
    <button class="icon danger" title="Remove" onclick={() => remove(i)}>✕</button>
  </div>
{/each}
<form class="rowline bang" onsubmit={(e) => (e.preventDefault(), add())}>
  <input type="text" bind:value={key} placeholder="jp" aria-label="New bang name" />
  <input type="text" bind:value={url} placeholder="https://jisho.org/search/%s" aria-label="New bang URL" />
  <button class="btn small" disabled={!key.trim() || !url.trim()}>Add</button>
</form>

<details>
  <summary>Built-in bangs</summary>
  <ul class="builtin">
    {#each BUILT_IN_BANGS as b (b.key)}
      <li><code>!{b.key}</code> {b.name}</li>
    {/each}
  </ul>
</details>

<style>
  .engine {
    max-width: 260px;
  }

  h3 {
    margin: 22px 0 4px;
    font-size: 0.95rem;
    font-weight: 600;
  }

  .bang {
    display: grid;
    grid-template-columns: 110px 1fr auto;
  }

  details {
    margin-top: 16px;
    font-size: 0.85rem;
  }

  summary {
    cursor: pointer;
    color: var(--text-muted);
  }

  .builtin {
    columns: 3 180px;
    margin: 10px 0 0;
    padding: 0;
    list-style: none;
    color: var(--text-muted);
  }

  .builtin li {
    padding: 2px 0;
  }

  code {
    color: var(--accent);
  }
</style>
