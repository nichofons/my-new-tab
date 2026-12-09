<script lang="ts">
  import HiddenCard from './components/HiddenCard.svelte';
  import PrivacyToggle from './components/PrivacyToggle.svelte';
  import StatusBadge from './components/StatusBadge.svelte';
  import Anki from './widgets/Anki.svelte';
  import Bookmarks from './widgets/Bookmarks.svelte';
  import Clock from './widgets/Clock.svelte';
  import News from './widgets/News.svelte';
  import Tasks from './widgets/Tasks.svelte';
  import Twitch from './widgets/Twitch.svelte';
  import Weather from './widgets/Weather.svelte';
  import YouTube from './widgets/YouTube.svelte';
  import { connection } from './lib/connection.svelte';

  const widgets = $derived(connection.data?.widgets);
  const privacy = $derived(connection.privacy);
  const placeholders = $derived(privacy?.hiddenWidgets !== 'remove');
</script>

<div class="page">
  <header>
    <Clock />
    <div class="status">
      <StatusBadge />
      <PrivacyToggle />
      <a class="gear" href="./settings.html" title="Settings" aria-label="Settings">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z" />
        </svg>
      </a>
    </div>
  </header>

  <main>
    {#if widgets?.weather?.hidden}
      {#if placeholders}<HiddenCard title="Weather" wide />{/if}
    {:else}
      <Weather entry={widgets?.weather} />
    {/if}

    {#if widgets?.tasks?.hidden}
      {#if placeholders}<HiddenCard title="Tasks" />{/if}
    {:else}
      <Tasks entry={widgets?.tasks} />
    {/if}

    {#if widgets?.anki?.hidden}
      {#if placeholders}<HiddenCard title="Anki" />{/if}
    {:else}
      <Anki entry={widgets?.anki} />
    {/if}

    {#if widgets?.bookmarks?.hidden || (privacy?.active && !widgets?.bookmarks?.data?.groups.length)}
      {#if placeholders}<HiddenCard title="Bookmarks" />{/if}
    {:else}
      <Bookmarks entry={widgets?.bookmarks} />
    {/if}

    {#if widgets?.twitch?.hidden}
      {#if placeholders}<HiddenCard title="Twitch" />{/if}
    {:else}
      <Twitch entry={widgets?.twitch} />
    {/if}

    {#if widgets?.youtube?.hidden}
      {#if placeholders}<HiddenCard title="YouTube" />{/if}
    {:else}
      <YouTube entry={widgets?.youtube} />
    {/if}

    {#if widgets?.news?.hidden}
      {#if placeholders}<HiddenCard title="News" wide />{/if}
    {:else}
      <News entry={widgets?.news} />
    {/if}
  </main>
</div>

<style>
  .page {
    max-width: 1400px;
    margin: 0 auto;
    padding: 40px 40px 48px;
  }

  header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    margin-bottom: 28px;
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

  .gear:hover {
    background: var(--surface-hover);
    color: var(--text);
  }

  main {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
    gap: var(--gap);
    align-items: start;
  }

  @media (max-width: 760px) {
    .page {
      padding: 24px 16px;
    }
  }
</style>
