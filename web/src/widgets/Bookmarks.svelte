<script lang="ts">
  // All bookmarks in one wide card, as a single grid with no breaks between groups. In arrange mode (E) the groups
  // show and the icons can be dragged into a new order, including into another group; the rest of the card still
  // moves the card. On a narrow page (2 columns or fewer) whoever is live leads the grid, in place of the Live card.
  import Card from '../components/Card.svelte';
  import LiveFace from '../components/LiveFace.svelte';
  import { HttpError, SERVER, type BookmarkGroup } from '../lib/api';
  import type { Face } from '../lib/live';
  import { settingsApi } from '../lib/settings';

  let { groups, editing = false, live = [] }: { groups: BookmarkGroup[]; editing?: boolean; live?: Face[] } =
    $props();

  // Icons that failed to load fall back to a letter tile.
  let broken = $state<Record<string, boolean>>({});

  // The order being dragged into shape (and, after letting go, until the server's copy arrives).
  let work = $state<BookmarkGroup[] | null>(null);
  let dragging = $state<string | null>(null);
  let failed = $state('');
  const shown = $derived(work ?? groups);
  const orderOf = (gs: BookmarkGroup[]) => JSON.stringify(gs.map((g) => g.tiles.map((t) => t.url)));

  $effect(() => {
    groups; // fresh data from the server replaces the local copy
    if (!dragging) work = null;
  });

  function start(e: DragEvent, url: string): void {
    dragging = url;
    failed = '';
    work = structuredClone($state.snapshot(groups));
    e.dataTransfer!.effectAllowed = 'move';
    e.dataTransfer!.setData('text/plain', url);
  }

  /** Put the dragged link before or after `target`, or at the end of group `into`. */
  function shift(target: string | null, after: boolean, into?: string): void {
    if (!work || !dragging || target === dragging) return;
    let tile;
    for (const g of work) {
      const i = g.tiles.findIndex((t) => t.url === dragging);
      if (i >= 0) [tile] = g.tiles.splice(i, 1);
    }
    if (!tile) return;
    for (const g of work) {
      const j = target ? g.tiles.findIndex((t) => t.url === target) : g.name === into ? g.tiles.length : -1;
      if (j >= 0) return void g.tiles.splice(target && after ? j + 1 : j, 0, tile);
    }
  }

  function overTile(e: DragEvent, url: string): void {
    if (!dragging) return;
    e.preventDefault();
    e.stopPropagation();
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    shift(url, e.clientX > r.left + r.width / 2);
  }

  function overGroup(e: DragEvent, name: string): void {
    if (!dragging) return;
    e.preventDefault();
    if (e.target === e.currentTarget) shift(null, true, name); // the empty part of a group: go to its end
  }

  async function finish(): Promise<void> {
    dragging = null;
    if (!work || orderOf(work) === orderOf(groups)) return void (work = null);
    try {
      await settingsApi.reorderBookmarks(work.map((g) => ({ group: g.name, urls: g.tiles.map((t) => t.url) })));
    } catch (e) {
      work = null;
      failed =
        e instanceof HttpError && e.status === 423
          ? "Bookmarks can't be rearranged while privacy mode is on."
          : e instanceof HttpError
            ? `Couldn't save the new order: ${e.message}`
            : "Couldn't save the new order: is the server running?";
    }
  }
</script>

{#snippet link(tile: BookmarkGroup['tiles'][number])}
  <a
    href={tile.url}
    title={editing ? `Drag to move ${tile.name}` : tile.url}
    draggable={editing ? 'true' : undefined}
    ondragstart={(e) => (editing ? start(e, tile.url) : undefined)}
    ondragend={finish}
    onclick={(e) => editing && e.preventDefault()}
  >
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
        draggable="false"
        onerror={() => (broken[tile.domain] = true)}
      />
    {/if}
    <span class="name">{tile.name}</span>
  </a>
{/snippet}

{#if shown.length && !editing}
  <!-- Day to day: one unbroken grid of icons, groups and all. -->
  <Card>
    <ul>
      {#each live as f (f.key)}
        <li>
          <a href={f.url} title={f.tip}>
            <LiveFace face={f} size={32} />
            <span class="name">{f.name}</span>
          </a>
        </li>
      {/each}
      {#each shown.flatMap((g) => g.tiles) as tile (tile.url)}
        <li>{@render link(tile)}</li>
      {/each}
    </ul>
    {#if failed}<p class="failed">{failed}</p>{/if}
  </Card>
{:else if shown.length}
  <!-- Arranging: the groups show, since the group a link lands in decides if it shows while you stream. -->
  <Card title="Bookmarks · drag icons to reorder">
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="groups editing" ondragover={(e) => dragging && e.preventDefault()} ondrop={(e) => e.preventDefault()}>
      {#each shown as group (group.name)}
        <section style:flex="{group.tiles.length} 1 {Math.min(Math.max(group.tiles.length, 2), 3) * 96}px">
          <h3>{group.name} <span class:safe={group.safeOnStream}>{group.safeOnStream ? 'shown on stream' : 'hidden on stream'}</span></h3>
          <ul ondragover={(e) => overGroup(e, group.name)}>
            {#each group.tiles as tile (tile.url)}
              <li class:lifted={dragging === tile.url} ondragover={(e) => overTile(e, tile.url)}>{@render link(tile)}</li>
            {/each}
          </ul>
        </section>
      {/each}
    </div>
    {#if failed}<p class="failed">{failed}</p>{/if}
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

  /* In arrange mode the icons sit above the grid's move-the-card layer, so they can be dragged themselves. */
  .editing li {
    position: relative;
    z-index: 1;
  }

  .editing a {
    cursor: grab;
    outline: 1px dashed transparent;
  }

  .editing a:hover {
    outline-color: color-mix(in srgb, var(--accent) 45%, transparent);
  }

  .editing ul {
    min-height: 70px;
  }

  h3 {
    margin: 0 0 4px 6px;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted);
  }

  h3 span {
    margin-left: 6px;
    font-weight: 400;
    letter-spacing: 0;
    text-transform: none;
    color: var(--warn);
  }

  h3 span.safe {
    color: var(--ok);
  }

  .lifted {
    opacity: 0.35;
  }

  .failed {
    margin: 10px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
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
