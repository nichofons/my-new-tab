<script lang="ts">
  import Grid from './components/Grid.svelte';
  import HiddenCard from './components/HiddenCard.svelte';
  import PrivacyToggle from './components/PrivacyToggle.svelte';
  import SearchBar from './components/SearchBar.svelte';
  import ShortcutHelp from './components/ShortcutHelp.svelte';
  import StatusBadge from './components/StatusBadge.svelte';
  import Anki from './widgets/Anki.svelte';
  import Bookmarks from './widgets/Bookmarks.svelte';
  import Clock from './widgets/Clock.svelte';
  import News from './widgets/News.svelte';
  import Tasks from './widgets/Tasks.svelte';
  import Twitch from './widgets/Twitch.svelte';
  import Weather from './widgets/Weather.svelte';
  import YouTube from './widgets/YouTube.svelte';
  import { layoutApi, type WidgetId } from './lib/api';
  import { connection } from './lib/connection.svelte';
  import { complete, type Item } from './lib/layout';
  import { actionFor } from './lib/shortcuts';

  const widgets = $derived(connection.data?.widgets);
  const privacy = $derived(connection.privacy);
  const placeholders = $derived(privacy?.hiddenWidgets !== 'remove');

  const TITLES: Record<string, string> = {
    tasks: 'Tasks', anki: 'Anki', bookmarks: 'Bookmarks',
    twitch: 'Twitch', youtube: 'YouTube', news: 'News',
  };
  const SPANS: Record<string, number> = { news: 2 };
  const span = (id: string) => SPANS[id] ?? 1;

  // Each bookmark group is its own card: "bookmarks:<group>". With no group to show, one "bookmarks" card.
  const groups = $derived(widgets?.bookmarks?.data?.groups ?? []);
  const bookmarksHidden = $derived(!!widgets?.bookmarks?.hidden || (!!privacy?.active && !groups.length));

  function hidden(id: string): boolean {
    return id === 'bookmarks' ? bookmarksHidden : !!widgets?.[id as WidgetId]?.hidden;
  }

  // Twitch only shows up while one of your streamers is live (or while it still needs setting up).
  const twitch = $derived(widgets?.twitch?.data);
  const twitchShown = $derived(!!twitch && (twitch.setupNeeded || twitch.channels.some((c) => c.live)));

  // Every card on the page, in the default order. Hidden ones leave a placeholder, or go when that's turned off.
  // The weather is in the header, not a card.
  const ids = $derived(
    ['tasks', 'anki', 'bookmarks', 'twitch', 'youtube', 'news']
      .flatMap((id) => (id === 'bookmarks' && !bookmarksHidden && groups.length ? groups.map((g) => `bookmarks:${g.name}`) : [id]))
      .filter((id) => id !== 'twitch' || twitchShown)
      .filter((id) => placeholders || !hidden(id)),
  );

  let cols = $state(1);
  let editing = $state(false);
  let saveError = $state('');
  const saved = $derived(connection.data?.layout?.[String(cols)]);
  const items = $derived(complete(saved, ids, span));

  async function save(next: Item[]) {
    saveError = '';
    connection.patchLayout(cols, next);
    try {
      await layoutApi.save(cols, next);
    } catch {
      saveError = "Couldn't save the layout: is the server running?";
    }
  }

  // Bookmarks in the order their cards are laid out, for the number keys.
  const tiles = $derived(
    items
      .filter((i) => i.id.startsWith('bookmarks:'))
      .flatMap((i) => groups.find((g) => `bookmarks:${g.name}` === i.id)?.tiles ?? []),
  );

  let help = $state(false);

  function onkey(e: KeyboardEvent) {
    const action = actionFor(e);
    if (!action) return;
    if (action === 'escape') {
      if (help) help = false;
      else if (editing) editing = false;
      else return;
    } else if (typeof action === 'object') {
      const tile = tiles[action.bookmark - 1];
      if (!tile) return;
      location.href = tile.url;
    } else if (action === 'search') {
      document.querySelector<HTMLInputElement>('input[type="search"]')?.focus();
    } else if (action === 'task') {
      const input = document.querySelector<HTMLInputElement>('input[aria-label="Add a task"]');
      if (!input) return;
      input.focus();
    } else if (action === 'arrange') {
      editing = !editing;
    } else if (action === 'refresh') {
      connection.refresh();
    } else if (action === 'settings') {
      location.href = './settings.html';
    } else if (action === 'help') {
      help = !help;
    }
    e.preventDefault();
  }

  async function reset() {
    saveError = '';
    connection.patchLayout(cols, null);
    try {
      await layoutApi.reset(cols);
    } catch {
      saveError = "Couldn't reset the layout: is the server running?";
    }
  }
</script>

{#snippet card(id: string)}
  {#if id.startsWith('bookmarks')}
    {#if bookmarksHidden}
      <HiddenCard title="Bookmarks" />
    {:else}
      <Bookmarks group={groups.find((g) => `bookmarks:${g.name}` === id)} />
    {/if}
  {:else if hidden(id)}
    <HiddenCard title={TITLES[id] ?? id} />
  {:else if id === 'tasks'}
    <Tasks entry={widgets?.tasks} />
  {:else if id === 'anki'}
    <Anki entry={widgets?.anki} />
  {:else if id === 'twitch'}
    <Twitch entry={widgets?.twitch} />
  {:else if id === 'youtube'}
    <YouTube entry={widgets?.youtube} />
  {:else if id === 'news'}
    <News entry={widgets?.news} />
  {/if}
{/snippet}

<svelte:window onkeydown={onkey} />
{#if help}<ShortcutHelp onclose={() => (help = false)} />{/if}

<div class="page">
  <header>
    <Clock />
    <SearchBar config={connection.data?.search} />
    <div class="right">
      <div class="status">
        <StatusBadge />
        <PrivacyToggle />
        <button
          class="gear"
          class:on={editing}
          onclick={() => (editing = !editing)}
          title="Arrange cards (E) · all shortcuts: ?"
          aria-label="Arrange cards"
          aria-pressed={editing}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
            stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect x="3" y="3" width="7" height="9" rx="1.5" /><rect x="14" y="3" width="7" height="5" rx="1.5" />
            <rect x="14" y="12" width="7" height="9" rx="1.5" /><rect x="3" y="16" width="7" height="5" rx="1.5" />
          </svg>
        </button>
        <a class="gear" href="./settings.html" title="Settings" aria-label="Settings">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
            stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z" />
          </svg>
        </a>
      </div>
      {#if !widgets?.weather?.hidden}<Weather entry={widgets?.weather} />{/if}
    </div>
  </header>

  {#if editing}
    <div class="editbar">
      <span>
        Arranging the <strong>{cols}-column</strong> layout. Each window size keeps its own. Drag a card to move it;
        drag its right edge to make it wider or narrower.
      </span>
      {#if saved}<button class="btn" onclick={reset}>Reset to automatic</button>{/if}
      <button class="btn primary" onclick={() => (editing = false)}>Done</button>
    </div>
  {/if}
  {#if saveError}<p class="save-error">{saveError}</p>{/if}

  <main>
    <Grid {items} {editing} bind:cols {card} onchange={save} />
  </main>
</div>

<style>
  .page {
    padding: 40px 40px 48px;
  }

  /* Clock, search, then status and weather; the search sits level with the time. */
  header {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    justify-items: center;
    gap: 32px;
    margin-bottom: 28px;
  }

  .right {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 4px;
  }

  .status {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .gear {
    display: grid;
    place-items: center;
    width: 30px;
    height: 30px;
    border-radius: 999px;
    color: var(--text-muted);
  }

  button.gear {
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
  }

  .gear:hover,
  .gear.on {
    background: var(--surface-hover);
    color: var(--text);
  }

  .gear.on {
    color: var(--accent);
  }

  .editbar {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: -12px 0 20px;
    padding: 10px 14px;
    border: 1px solid color-mix(in srgb, var(--accent) 35%, transparent);
    border-radius: 10px;
    background: color-mix(in srgb, var(--accent) 8%, var(--surface));
    font-size: 0.85rem;
  }

  .editbar span {
    flex: 1;
  }

  .btn {
    padding: 6px 12px;
    border: 1px solid var(--border);
    border-radius: 8px;
    background: var(--surface-hover);
    color: var(--text);
    font: inherit;
    cursor: pointer;
  }

  .btn.primary {
    border-color: var(--accent);
    background: var(--accent);
    color: #111;
    font-weight: 600;
  }

  .save-error {
    margin: -12px 0 16px;
    font-size: 0.8rem;
    color: var(--warn);
  }

  @media (max-width: 760px) {
    .page {
      padding: 24px 16px;
    }
  }
</style>
