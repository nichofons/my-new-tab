<script lang="ts">
  // Privacy indicator + manual override. Shortcut: Alt+Shift+P (works once the page has focus;
  // on a fresh new tab, Firefox focuses the address bar first).
  import { connection } from '../lib/connection.svelte';
  import { describe, nextManualMode } from '../lib/privacy';

  const p = $derived(connection.privacy);
  // A streaming or off-stream profile decides for itself: the button would only change your other profiles.
  const fixed = $derived(p?.profile === 'stream' || p?.profile === 'everyday');
  let busy = $state(false);
  let failed = $state(false);

  async function toggle() {
    if (!p || busy || fixed) return;
    busy = true;
    failed = false;
    try {
      await connection.setManual(nextManualMode(p));
    } catch {
      failed = true; // server unreachable: nothing changed
    } finally {
      busy = false;
    }
  }

  function onKey(e: KeyboardEvent) {
    if (e.altKey && e.shiftKey && e.code === 'KeyP') {
      e.preventDefault();
      toggle();
    }
  }
</script>

<svelte:window onkeydown={onKey} />

{#if p}
  <button
    class="privacy"
    class:on={p.active}
    class:quiet={!p.showIndicator}
    class:forced-off={p.reason === 'manual-off'}
    onclick={toggle}
    disabled={busy || fixed}
    title={failed ? 'Server not reachable: privacy mode unchanged.' : describe(p) + (fixed ? '' : ' (Alt+Shift+P)')}
    aria-pressed={p.active}
  >
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.4 7.5 9.5 4.3-1.1 7.5-4.9 7.5-9.5V6L12 3Z" />
      {#if p.active}<path d="m8.8 12 2.2 2.2 4.2-4.4" />{/if}
    </svg>
    {#if p.reason === 'profile-stream' && p.showIndicator}
      <span>Streaming profile</span>
    {:else if p.active && p.showIndicator}
      <span>{p.reason === 'obs-unconfirmed' ? 'Privacy mode · checking OBS' : 'Privacy mode'}</span>
    {:else if p.reason === 'manual-off'}
      <span>Privacy forced off</span>
    {/if}
  </button>
{/if}

<style>
  .privacy {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font: inherit;
    font-size: 0.8rem;
    padding: 4px 8px;
    border-radius: 999px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--text-muted);
    opacity: 0.55;
    cursor: pointer;
    transition: opacity 0.12s, background 0.12s;
  }

  .privacy:hover,
  .privacy:focus-visible {
    opacity: 1;
    background: var(--surface);
    border-color: var(--border);
    outline: none;
  }

  .privacy.on {
    opacity: 1;
    color: var(--ok);
    background: color-mix(in srgb, var(--ok) 10%, transparent);
    border-color: color-mix(in srgb, var(--ok) 35%, transparent);
  }

  /* showIndicator: false → keep the button, drop the colour, so nothing stands out on stream */
  .privacy.on.quiet {
    color: var(--text-muted);
    background: transparent;
    border-color: transparent;
    opacity: 0.55;
  }

  .privacy.forced-off {
    opacity: 1;
    color: var(--warn);
  }
</style>
