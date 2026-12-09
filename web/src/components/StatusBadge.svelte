<script lang="ts">
  import { connection } from '../lib/connection.svelte';
  import StartServer from './StartServer.svelte';
  import { ago } from '../lib/time';

  // Re-render the "x min ago" text every 30 s.
  let now = $state(Date.now());
  $effect(() => {
    const id = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(id);
  });
</script>

{#if connection.status === 'offline'}
  <button class="badge offline" onclick={() => connection.refresh()} title="Click to retry now">
    {#if connection.receivedAt}
      Offline · data from {ago(connection.receivedAt, now)}
    {:else}
      Server not reachable · retrying
    {/if}
  </button>
  <StartServer onstarted={async () => (await connection.refresh(), connection.status === 'online')} />
{:else if connection.status === 'connecting'}
  <span class="badge">Connecting…</span>
{/if}

<style>
  .badge {
    font: inherit;
    font-size: 0.8rem;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text-muted);
  }

  .offline {
    color: var(--warn);
    border-color: color-mix(in srgb, var(--warn) 40%, transparent);
    cursor: pointer;
  }
</style>
