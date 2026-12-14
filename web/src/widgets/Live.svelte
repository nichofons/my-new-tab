<script lang="ts">
  // Live: whoever of your Twitch and YouTube channels is live, as profile pictures in a thin ring, Twitch purple
  // or YouTube red (hover for the stream). When no one is live, it links to your Twitch and YouTube follows.
  import Card from '../components/Card.svelte';
  import { SERVER, type Widgets } from '../lib/api';
  import { compactCount, uptime } from '../lib/time';

  let { twitch, youtube }: { twitch: Widgets['twitch'] | undefined; youtube: Widgets['youtube'] | undefined } =
    $props();

  type Face = { key: string; site: 'twitch' | 'youtube'; name: string; avatar: string | null; url: string; tip: string };

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(t);
  });

  const tw = $derived(twitch?.data);
  const yt = $derived(youtube?.data);
  const faces = $derived.by((): Face[] => {
    const out: Face[] = [];
    for (const c of tw?.channels ?? []) {
      if (!c.live) continue;
      out.push({
        key: 't' + c.login,
        site: 'twitch',
        name: c.name,
        avatar: c.avatar ?? null,
        url: `https://www.twitch.tv/${c.login}`,
        tip: `${c.name} · ${c.game || 'live'} · ${compactCount(c.viewers)} watching · ${uptime(c.startedAt, now)}\n${c.title}`,
      });
    }
    const avatars = new Map(yt?.channels.map((c) => [c.id, c.avatar]) ?? []);
    for (const v of yt?.live ?? []) {
      const watching = v.viewers != null ? ` · ${compactCount(v.viewers)} watching` : '';
      out.push({
        key: 'y' + v.id,
        site: 'youtube',
        name: v.channel,
        avatar: avatars.get(v.channelId) ?? null,
        url: `https://www.youtube.com/watch?v=${v.id}`,
        tip: `${v.channel} · YouTube${watching} · ${uptime(v.startedAt, now)}\n${v.title}`,
      });
    }
    return out;
  });
  const failed = $derived(twitch?.error ? twitch : youtube?.error ? youtube : twitch);

  let broken = $state<Record<string, boolean>>({});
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
          <a href={f.url} title={f.tip} class={f.site}>
            {#if f.avatar && !broken[f.key]}
              <img src={SERVER + f.avatar} alt={f.name} width="56" height="56" onerror={() => (broken[f.key] = true)} />
            {:else}
              <span class="letter">{f.name.slice(0, 1).toUpperCase()}</span>
            {/if}
          </a>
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
    width: 56px;
    height: 56px;
    border-radius: 50%;
    /* a thin ring: Twitch purple or YouTube red */
    box-shadow:
      0 0 0 1.5px var(--surface),
      0 0 0 3px var(--ring);
    transition: transform 0.12s;
  }

  .faces a.twitch {
    --ring: #9146ff;
  }

  .faces a.youtube {
    --ring: #ff0033;
  }

  .faces a:hover {
    transform: scale(1.07);
  }

  .faces img,
  .faces .letter {
    width: 100%;
    height: 100%;
    border-radius: 50%;
    object-fit: cover;
  }

  .faces .letter {
    display: grid;
    place-items: center;
    background: var(--surface-hover);
    font-weight: 600;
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
