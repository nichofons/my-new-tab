<script lang="ts">
  import type { Widgets } from '../lib/api';

  let { entry }: { entry: Widgets['bookmarks'] | undefined } = $props();
  const groups = $derived(entry?.data?.groups ?? []);
</script>

{#each groups as group (group.group)}
  <section class="card">
    <h2>{group.group}</h2>
    <ul>
      {#each group.items ?? [] as item (item.url)}
        <li><a href={item.url}>{item.name}</a></li>
      {/each}
    </ul>
  </section>
{:else}
  <section class="card">
    <h2>Bookmarks</h2>
    <p class="empty">No bookmarks yet. Add some to config.json.</p>
  </section>
{/each}

<style>
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  a {
    display: block;
    padding: 8px 12px;
    border-radius: 8px;
    background: var(--surface-hover);
  }

  a:hover {
    color: var(--accent);
  }

  .empty {
    margin: 0;
    color: var(--text-muted);
  }
</style>
