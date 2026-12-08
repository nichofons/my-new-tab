<script lang="ts">
  import StatusBadge from './components/StatusBadge.svelte';
  import Bookmarks from './widgets/Bookmarks.svelte';
  import Clock from './widgets/Clock.svelte';
  import { connection } from './lib/connection.svelte';

  const widgets = $derived(connection.data?.widgets);
</script>

<header>
  <Clock />
  <StatusBadge />
</header>

<main>
  <Bookmarks entry={widgets?.bookmarks} />
</main>

<style>
  header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    padding: 32px 40px 16px;
  }

  main {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: var(--gap);
    padding: 16px 40px 40px;
  }
</style>
