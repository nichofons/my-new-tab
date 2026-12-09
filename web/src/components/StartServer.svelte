<script lang="ts">
  // "Start server" for when the server is off: asks the helper to start it, then keeps checking until it answers.
  import { canStartServer, startServer } from '../lib/launcher';

  let { onstarted }: { onstarted: () => Promise<boolean> } = $props();

  let busy = $state(false);
  let problem = $state('');

  async function start() {
    busy = true;
    problem = '';
    try {
      await startServer();
      // The server takes a second or two to come up.
      for (let i = 0; i < 20; i++) {
        await new Promise((r) => setTimeout(r, 750));
        if (await onstarted()) return;
      }
      problem = "Started it, but it isn't answering. See data\server.log.";
    } catch (e) {
      problem = e instanceof Error ? e.message : String(e);
    } finally {
      busy = false;
    }
  }
</script>

{#if canStartServer()}
  <button class="start" onclick={start} disabled={busy}>{busy ? 'Starting…' : 'Start server'}</button>
  {#if problem}<span class="problem" title={problem}>{problem}</span>{/if}
{/if}

<style>
  .start {
    font: inherit;
    font-size: 0.8rem;
    padding: 4px 12px;
    border-radius: 999px;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #111;
    font-weight: 600;
    cursor: pointer;
  }

  .start:disabled {
    opacity: 0.7;
    cursor: default;
  }

  .problem {
    max-width: 320px;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
