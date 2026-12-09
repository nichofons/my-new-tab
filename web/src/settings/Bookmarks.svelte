<script lang="ts">
  // Bookmark groups and their links.
  import { move, type Cfg } from '../lib/settings';

  let { groups = $bindable() }: { groups: Cfg['bookmarks'] } = $props();
</script>

<p class="help">
  "Show while streaming" keeps a group on screen in privacy mode; other groups are hidden then.
</p>

{#each groups as g, gi (gi)}
  <div class="sub">
    <div class="rowline">
      <input type="text" class="gname" bind:value={g.group} placeholder="Group name" aria-label="Group name" />
      <label class="check stream"><input type="checkbox" bind:checked={g.safeOnStream} /> Show while streaming</label>
      <button class="icon" title="Move up" disabled={gi === 0} onclick={() => move(groups, gi, gi - 1)}>↑</button>
      <button class="icon" title="Move down" disabled={gi === groups.length - 1} onclick={() => move(groups, gi, gi + 1)}
        >↓</button
      >
      <button
        class="icon danger"
        title="Remove group"
        onclick={() => (!g.items?.length || confirm(`Remove the "${g.group}" group and its links?`)) && groups.splice(gi, 1)}
        >✕</button
      >
    </div>
    <div class="items">
      {#each g.items ?? [] as b, bi (bi)}
        <div class="rowline">
          <input type="text" class="name" bind:value={b.name} placeholder="Name" aria-label="Link name" />
          <input type="url" bind:value={b.url} placeholder="https://…" aria-label="Link URL" />
          <button class="icon" title="Move up" disabled={bi === 0} onclick={() => move(g.items!, bi, bi - 1)}>↑</button>
          <button class="icon danger" title="Remove link" onclick={() => g.items!.splice(bi, 1)}>✕</button>
        </div>
      {/each}
      <button class="btn small add" onclick={() => (g.items ??= []).push({ name: '', url: 'https://' })}>+ Link</button>
    </div>
  </div>
{/each}
<button class="btn small add" onclick={() => groups.push({ group: 'New group', safeOnStream: false, items: [] })}
  >+ Group</button
>

<style>
  .gname {
    font-weight: 600;
  }

  .stream {
    flex: none;
    margin: 0 6px;
    font-size: 0.8rem !important;
    color: var(--text-muted);
  }

  .items {
    margin: 8px 0 0 18px;
  }

  .name {
    flex: 0 0 34%;
  }
</style>
