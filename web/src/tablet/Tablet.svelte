<script lang="ts">
  // One tile per address: /tp/live, /tp/schedule, /tp/weather, /tp/clock. Each fills its Touch Portal web view.
  import { client, start } from './client.svelte';
  import Live from './Live.svelte';
  import Schedule from './Schedule.svelte';
  import Weather from './Weather.svelte';
  import Clock from './Clock.svelte';

  const view = location.pathname.replace(/^\/tp\/?/, '').replace(/\/$/, '') || 'clock';
  if (view !== 'clock') start();
</script>

<main class="tile">
  {#if view === 'clock'}
    <Clock />
  {:else if client.error}
    <p class="note">{client.error}</p>
  {:else if !client.data}
    <p class="note">{client.offline ? 'new-tab is not reachable' : 'Loading…'}</p>
  {:else if view === 'live'}
    <Live data={client.data} />
  {:else if view === 'schedule'}
    <Schedule data={client.data} />
  {:else if view === 'weather'}
    <Weather data={client.data} />
  {:else}
    <p class="note">Unknown tile “{view}”</p>
  {/if}
  {#if client.offline && client.data}<span class="stale" title="Can't reach new-tab; showing the last data"></span>{/if}
</main>

<style>
  :global(html), :global(body) {
    margin: 0;
    height: 100%;
    background: #282828; /* Touch Portal's page grey, so tiles blend in */
    color: #e4e6ee;
    font-family: 'Segoe UI', Roboto, system-ui, sans-serif;
    font-size: 14px;
    line-height: 1.3;
    overflow: hidden;
    -webkit-user-select: none;
    user-select: none;
  }
  :global(*) { box-sizing: border-box; }
  :global(:root) {
    --muted: #9aa0aa;
    --surface: #303236;
    --border: #3e424a;
    --accent: #7aa2f7;
    --live: #e5484d;
    --rain: #6ea8fe;
  }
  .tile { position: relative; height: 100%; padding: 6px; display: flex; flex-direction: column; }
  .note { margin: auto; color: var(--muted); text-align: center; }
  .stale { position: absolute; top: 4px; right: 4px; width: 8px; height: 8px; border-radius: 50%; background: #e0af68; }
</style>
