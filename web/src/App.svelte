<script lang="ts">
  import Grid from './components/Grid.svelte';
  import { liveFaces } from './lib/live';
  import HiddenCard from './components/HiddenCard.svelte';
  import PrivacyToggle from './components/PrivacyToggle.svelte';
  import SearchBar from './components/SearchBar.svelte';
  import ShortcutHelp from './components/ShortcutHelp.svelte';
  import StatusBadge from './components/StatusBadge.svelte';
  import Anki from './widgets/Anki.svelte';
  import Bookmarks from './widgets/Bookmarks.svelte';
  import Clock from './widgets/Clock.svelte';
  import Live from './widgets/Live.svelte';
  import News from './widgets/News.svelte';
  import Tasks from './widgets/Tasks.svelte';
  import Weather from './widgets/Weather.svelte';
  import Week from './widgets/Week.svelte';
  import { layoutApi, type WidgetId } from './lib/api';
  import { connection } from './lib/connection.svelte';
  import { complete, mergeBookmarks, renameCard, type Item } from './lib/layout';
  import { actionFor } from './lib/shortcuts';
  import { profileMode } from './lib/profile';

  const widgets = $derived(connection.data?.widgets);
  const privacy = $derived(connection.privacy);
  const placeholders = $derived(privacy?.hiddenWidgets !== 'remove');

  const TITLES: Record<string, string> = {
    tasks: 'Tasks', anki: 'Anki', bookmarks: 'Bookmarks',
    live: 'Live', news: 'News',
  };
  const SPANS: Record<string, number> = { bookmarks: 3, news: 3 };
  const span = (id: string) => SPANS[id] ?? 1;

  // All bookmark groups share one wide card.
  const groups = $derived(widgets?.bookmarks?.data?.groups ?? []);
  const bookmarksHidden = $derived(!!widgets?.bookmarks?.hidden || (!!privacy?.active && !groups.length));

  function hidden(id: string): boolean {
    if (id === 'bookmarks') return bookmarksHidden;
    if (id === 'live') return !!widgets?.twitch?.hidden && !!widgets?.youtube?.hidden;
    return !!widgets?.[id as WidgetId]?.hidden;
  }

  // Every card on the page, in the default order. Hidden ones leave a placeholder, or go when that's turned off.
  // The weather is in the header, not a card.
  let cols = $state(1);
  let inner = $state(0); // the grid's width: the header and footer line up with it

  // On a narrow page (2 columns or fewer) there's no Live card: whoever is live shows at the end of the bookmarks.
  const compact = $derived(cols <= 2);
  // The streaming profile has no Tasks card at all: not even an empty one in its place.
  const streamProfile = profileMode() === 'stream';
  const ids = $derived(
    ['bookmarks', 'tasks', 'anki', 'live', 'news']
      .filter((id) => id !== 'live' || !compact)
      .filter((id) => id !== 'tasks' || !streamProfile)
      .filter((id) => placeholders || !hidden(id)),
  );
  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(t);
  });
  const liveInBookmarks = $derived(
    compact
      ? liveFaces(
          widgets?.twitch?.hidden ? null : widgets?.twitch?.data,
          widgets?.youtube?.hidden ? null : widgets?.youtube?.data,
          now,
        )
      : [],
  );

  let editing = $state(false);
  let saveError = $state('');
  const saved = $derived(
    renameCard(mergeBookmarks(connection.data?.layout?.[String(cols)], span('bookmarks')), 'twitch', 'live'),
  );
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

  // Bookmarks in the order they appear in the card, for the number keys.
  const tiles = $derived(bookmarksHidden ? [] : groups.flatMap((g) => g.tiles));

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
  {#if id === 'bookmarks'}
    {#if bookmarksHidden}
      <HiddenCard title="Bookmarks" />
    {:else}
      <Bookmarks {groups} {editing} live={liveInBookmarks} />
    {/if}
  {:else if hidden(id)}
    <HiddenCard title={TITLES[id] ?? id} />
  {:else if id === 'tasks'}
    <Tasks entry={widgets?.tasks} />
  {:else if id === 'anki'}
    <Anki entry={widgets?.anki} privacy={!!privacy?.active} />
  {:else if id === 'live'}
    <Live twitch={widgets?.twitch} youtube={widgets?.youtube} />
  {:else if id === 'news'}
    <News entry={widgets?.news} youtube={widgets?.youtube} />
  {/if}
{/snippet}

<svelte:window onkeydown={onkey} />
{#if help}<ShortcutHelp onclose={() => (help = false)} />{/if}

<div class="page" style="--frame: {inner ? inner + 'px' : 'none'}">
  <header>
    <Clock />
    <SearchBar config={connection.data?.search} />
    <div class="right">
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

  {#if !(widgets?.calendar?.hidden && !placeholders)}
    <div class="week"><Week entry={widgets?.calendar} /></div>
  {/if}

  <main>
    <Grid
      {items}
      {editing}
      waiting={!connection.data && connection.status === 'connecting'}
      bind:cols
      bind:inner
      {card}
      onchange={save}
    />
  </main>

  <footer>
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
  </footer>
</div>

<style>
  .page {
    padding: 40px 40px 48px;
  }

  /* Clock, search, then weather; the search sits level with the time. */
  header {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    justify-items: center;
    gap: 32px;
    max-width: var(--frame);
    margin: 0 auto 28px;
  }

  .right {
    justify-self: end;
  }

  /* Connection, privacy, arrange and settings, bottom right under the cards. */
  footer {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    gap: 8px;
    max-width: var(--frame);
    margin: 28px auto 0;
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
    max-width: var(--frame);
    margin: -12px auto 20px;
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

  /* The week strip, as wide as the cards under it. */
  .week {
    max-width: var(--frame);
    margin: 0 auto var(--gap);
  }

  .save-error {
    max-width: var(--frame);
    margin: -12px auto 16px;
    font-size: 0.8rem;
    color: var(--warn);
  }

  @media (max-width: 760px) {
    .page {
      padding: 24px 16px;
    }
  }
</style>
