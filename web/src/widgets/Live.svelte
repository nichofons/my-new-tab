<script lang="ts">
  // Live: whoever of your Twitch and YouTube channels is live, as profile pictures in a thin ring, Twitch purple
  // or YouTube red (hover for the stream). When no one is live, it links to your Twitch and YouTube follows.
  import Card from '../components/Card.svelte';
  import LiveFace from '../components/LiveFace.svelte';
  import type { Widgets } from '../lib/api';
  import { liveFaces } from '../lib/live';

  let { twitch, youtube }: { twitch: Widgets['twitch'] | undefined; youtube: Widgets['youtube'] | undefined } =
    $props();

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(t);
  });

  const tw = $derived(twitch?.data);
  const faces = $derived(liveFaces(tw, youtube?.data, now));
  const failed = $derived(twitch?.error ? twitch : youtube?.error ? youtube : twitch);
</script>

<Card title="Live" updatedAt={failed?.updatedAt} error={failed?.error}>
  {#if tw?.setupNeeded}
    <p class="empty">
      To see who's live on Twitch, register a free app at
      <a class="inline" href="https://dev.twitch.tv/console/apps">dev.twitch.tv</a> and add its client ID and secret in
      <a class="inline" href="./settings.html#secrets">Settings</a>.
    </p>
  {/if}
  {#if faces.length}
    <ul class="faces">
      {#each faces as f (f.key)}
        <li>
          <a href={f.url} title={f.tip}><LiveFace face={f} size={56} /></a>
        </li>
      {/each}
    </ul>
  {:else if !tw?.setupNeeded}
    <p class="empty">
      No one's live ·
      <a class="inline" href="https://www.twitch.tv/directory/following">Twitch</a> ·
      <a class="inline" href="https://www.youtube.com/feed/subscriptions">YouTube</a>
    </p>
  {/if}

  {#if tw?.unknown.length}
    <p class="warn">Not found on Twitch: {tw.unknown.join(', ')}</p>
  {/if}
</Card>

<style>
  .faces {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
  }

  .faces a {
    display: block;
    border-radius: 50%;
    transition: transform 0.12s;
  }

  .faces a:hover {
    transform: scale(1.07);
  }

  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .empty {
    margin: 6px 0 12px;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .inline {
    color: var(--accent);
  }

  .warn {
    margin: 10px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
