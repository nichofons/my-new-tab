<script lang="ts">
  import StatusBadge from './components/StatusBadge.svelte';
  import Bookmarks from './widgets/Bookmarks.svelte';
  import Clock from './widgets/Clock.svelte';
  import Weather from './widgets/Weather.svelte';
  import { connection } from './lib/connection.svelte';

  const widgets = $derived(connection.data?.widgets);
</script>

<div class="page">
  <header>
    <Clock />
    <StatusBadge />
  </header>

  <main>
    <Weather entry={widgets?.weather} />
    <Bookmarks entry={widgets?.bookmarks} />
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
