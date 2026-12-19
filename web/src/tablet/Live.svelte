<script lang="ts">
  // Live, like the new tab's Live card: whoever of your Twitch and YouTube channels is live, as profile pictures in
  // a thin ring, Twitch purple or YouTube red. No links: tapping would navigate the tile away.
  import LiveFace from '../components/LiveFace.svelte';
  import { liveFaces } from '../lib/live';
  import { withToken, type ClientData } from './client.svelte';

  let { data }: { data: ClientData } = $props();

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(t);
  });

  const faces = $derived(liveFaces(data.widgets.twitch?.data, data.widgets.youtube?.data, now));
</script>

<div class="head">Live</div>
{#if faces.length}
  <ul>
    {#each faces as f (f.key)}
      <li title={f.tip}><LiveFace face={f} size={56} src={withToken(f.avatar)} /></li>
    {/each}
  </ul>
{:else}
  <p class="empty">No one's live</p>
{/if}

<style>
  .head { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); margin: 0 2px 8px; }
  /* The ring's gap matches the tile's background, as the card's matches the card. */
  ul { --surface: #282828; --surface-hover: #3e424a; --text: #e4e6ee; list-style: none; margin: 0; padding: 4px; display: flex; flex-wrap: wrap; gap: 14px; overflow-y: auto; }
  .empty { margin: 0 2px; color: var(--muted); font-size: 0.9rem; }
</style>
