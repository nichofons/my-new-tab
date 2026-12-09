<script lang="ts">
  // The list of keyboard shortcuts, opened with "?".
  import { SHORTCUTS } from '../lib/shortcuts';

  let { onclose }: { onclose: () => void } = $props();
</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="backdrop" role="presentation" onclick={onclose}>
  <div class="panel" role="dialog" aria-modal="true" aria-label="Keyboard shortcuts" tabindex="-1" onclick={(e) => e.stopPropagation()}>
    <h2>Keyboard shortcuts</h2>
    <dl>
      {#each SHORTCUTS as s (s.keys)}
        <dt><kbd>{s.keys}</kbd></dt>
        <dd>{s.does}</dd>
      {/each}
    </dl>
    <p>
      They work once the page has focus. A new tab starts with the address bar focused: click the page first, or
      press F6.
    </p>
  </div>
</div>

<style>
  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: grid;
    place-items: center;
    background: rgb(0 0 0 / 0.55);
  }

  .panel {
    width: min(460px, calc(100vw - 32px));
    padding: 20px 22px;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    box-shadow: 0 20px 60px rgb(0 0 0 / 0.5);
  }

  h2 {
    margin: 0 0 14px;
    font-size: 1rem;
  }

  dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 8px 16px;
    margin: 0;
    font-size: 0.88rem;
  }

  dt {
    text-align: right;
  }

  dd {
    margin: 0;
    color: var(--text-muted);
  }

  kbd {
    padding: 1px 7px;
    border: 1px solid var(--border);
    border-bottom-width: 2px;
    border-radius: 5px;
    background: var(--surface-hover);
    font: inherit;
    font-size: 0.8rem;
    white-space: nowrap;
  }

  p {
    margin: 16px 0 0;
    font-size: 0.78rem;
    color: var(--text-muted);
  }
</style>
