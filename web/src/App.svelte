<script lang="ts">
  import HiddenCard from './components/HiddenCard.svelte';
  import PrivacyToggle from './components/PrivacyToggle.svelte';
  import StatusBadge from './components/StatusBadge.svelte';
  import Bookmarks from './widgets/Bookmarks.svelte';
  import Clock from './widgets/Clock.svelte';
  import News from './widgets/News.svelte';
  import Tasks from './widgets/Tasks.svelte';
  import Twitch from './widgets/Twitch.svelte';
  import Weather from './widgets/Weather.svelte';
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
