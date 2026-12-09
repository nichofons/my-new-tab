<script lang="ts">
  // All bookmark groups in one wide card, side by side; each group gets width in proportion to its links and
  // wraps onto its own row when the card is narrow.
  import Card from '../components/Card.svelte';
  import { SERVER, type BookmarkGroup } from '../lib/api';

  let { groups }: { groups: BookmarkGroup[] } = $props();

  // Icons that failed to load fall back to a letter tile.
  let broken = $state<Record<string, boolean>>({});
</script>

{#if groups.length}
  <Card title="Bookmarks">
    <div class="groups">
      {#each groups as group (group.name)}
        <section style:flex="{group.tiles.length} 1 {Math.min(group.tiles.length, 3) * 96}px">
          <h3>{group.name}</h3>
          <ul>
            {#each group.tiles as tile (tile.url)}
              <li>
                <a href={tile.url} title={tile.url}>
                  {#if broken[tile.domain]}
                    <span class="icon letter">{tile.name.slice(0, 1).toUpperCase()}</span>
                  {:else}
                    <img
                      class="icon"
                      src="{SERVER}/api/favicon/{tile.domain}"
                      alt=""
                      width="32"
                      height="32"
                      loading="lazy"
                      onerror={() => (broken[tile.domain] = true)}
                    />
                  {/if}
                  <span class="name">{tile.name}</span>
                </a>
              </li>
            {/each}
          </ul>
        </section>
      {/each}
    </div>
  </Card>
{:else}
  <Card title="Bookmarks">
    <p class="empty">No bookmarks yet. Add some in <a class="inline" href="./settings.html#bookmarks">Settings</a>.</p>
  </Card>
{/if}

<style>
  .groups {
    display: flex;
    flex-wrap: wrap;
    gap: 14px 28px;
  }

  section {
    min-width: 0;
  }

  h3 {
    margin: 0 0 6px 6px;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted);
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(88px, 1fr));
    gap: 8px;
  }

  a {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 12px 6px 10px;
    border-radius: 10px;
    transition: background 0.12s;
  }

  a:hover,
  a:focus-visible {
    background: var(--surface-hover);
    outline: none;
  }

  .icon {
    width: 32px;
    height: 32px;
    border-radius: 8px;
    object-fit: contain;
  }

  .letter {
    display: grid;
    place-items: center;
    background: var(--surface-hover);
    color: var(--accent);
    font-weight: 600;
  }

  .name {
    font-size: 0.8rem;
    text-align: center;
    line-height: 1.25;
    color: var(--text-muted);
    max-width: 100%;
    /* wrap long names onto a second line, then truncate */
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  a:hover .name {
    color: var(--text);
  }

  .empty {
    margin: 0;
    color: var(--text-muted);
  }

  .empty a {
    display: inline;
    padding: 0;
    color: var(--accent);
  }
</style>
