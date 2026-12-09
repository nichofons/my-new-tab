<script lang="ts">
  // YouTube: live streams, upcoming streams and new uploads from your channels in config.json.
  import Card from '../components/Card.svelte';
  import { SERVER, type Widgets, type YouTubeVideo } from '../lib/api';
  import { ago, compactCount, duration, until, uptime } from '../lib/time';

  let { entry }: { entry: Widgets['youtube'] | undefined } = $props();

  const SHOWN = 6; // new uploads shown before "Show more"

  const data = $derived(entry?.data);
  const avatars = $derived(new Map(data?.channels.map((c) => [c.id, c.avatar]) ?? []));
  let expanded = $state(false);
  const recent = $derived(expanded ? (data?.recent ?? []) : (data?.recent.slice(0, SHOWN) ?? []));
  // Changes with each server update, so the browser fetches a fresh live frame.
  const bust = $derived(Math.floor(entry?.updatedAt ?? 0));

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(t);
  });

  let broken = $state<Record<string, boolean>>({});
  const url = (v: YouTubeVideo) => `https://www.youtube.com/${v.short ? 'shorts/' : 'watch?v='}${v.id}`;
  const published = (v: YouTubeVideo) => Date.parse(v.published) / 1000;
</script>

<Card title="YouTube" updatedAt={entry?.updatedAt} error={entry?.error}>
  {#if !data}
    <p class="empty">Loading channels…</p>
  {:else if !data.channels.length}
    <p class="empty">
      No channels yet. Add handles like @SomeChannel in <a class="inline" href="./settings.html#youtube">Settings</a>.
    </p>
  {:else}
    {#if data.live.length}
      <ul class="live">
        {#each data.live as v (v.id)}
          <li>
            <a href={url(v)} title={v.title}>
              <span class="frame">
                {#if !broken[v.id]}
                  <img
                    src="{SERVER}{v.thumbnail}?t={bust}"
                    alt=""
                    width="144"
                    height="81"
                    onerror={() => (broken[v.id] = true)}
                  />
                {/if}
                <span class="badge">LIVE</span>
                {#if v.viewers != null}<span class="corner left">{compactCount(v.viewers)}</span>{/if}
              </span>
              <span class="text">
                <span class="name">{v.channel}</span>
                <span class="title">{v.title}</span>
                <span class="meta">{uptime(v.startedAt, now)}</span>
              </span>
            </a>
          </li>
        {/each}
      </ul>
    {/if}

    {#if data.upcoming.length}
      <h3>Upcoming</h3>
      <ul class="upcoming">
        {#each data.upcoming as v (v.id)}
          {@const pic = avatars.get(v.channelId)}
          <li>
            <a href={url(v)} title={v.title}>
              {#if pic && !broken['a' + v.channelId]}
                <img
                  src={SERVER + pic}
                  alt=""
                  width="20"
                  height="20"
                  loading="lazy"
                  onerror={() => (broken['a' + v.channelId] = true)}
                />
              {:else}
                <span class="noavatar">{v.channel.slice(0, 1)}</span>
              {/if}
              <span class="title one">{v.title}</span>
              <span class="when">{until(v.scheduledStart, now)}</span>
            </a>
          </li>
        {/each}
      </ul>
    {/if}

    {#if data.live.length || data.upcoming.length}<h3>New uploads</h3>{/if}
    {#if recent.length}
      <ul class="recent">
        {#each recent as v (v.id)}
          <li>
            <a href={url(v)} title={v.title}>
              <span class="frame small">
                {#if !broken[v.id]}
                  <img
                    src={SERVER + v.thumbnail}
                    alt=""
                    width="112"
                    height="63"
                    loading="lazy"
                    onerror={() => (broken[v.id] = true)}
                  />
                {/if}
                {#if v.short}
                  <span class="corner right">Short</span>
                {:else if v.duration}
                  <span class="corner right">{duration(v.duration)}</span>
                {/if}
              </span>
              <span class="text">
                <span class="title">{v.title}</span>
                <span class="meta">{v.channel} · {ago(published(v), now)}</span>
              </span>
            </a>
          </li>
        {/each}
      </ul>
      {#if data.recent.length > SHOWN}
        <button class="more" onclick={() => (expanded = !expanded)}>
          {expanded ? 'Show fewer' : `Show ${data.recent.length - SHOWN} more`}
        </button>
      {/if}
    {:else}
      <p class="empty">No new uploads lately.</p>
    {/if}
  {/if}

  {#if data?.setupNeeded && data.channels.length}
    <p class="note">
      Live and upcoming streams need a YouTube API key: add one in
      <a class="inline" href="./settings.html#secrets">Settings</a>.
    </p>
  {/if}
  {#if data?.unknown.length}
    <p class="warn">Not found on YouTube: {data.unknown.join(', ')}</p>
  {/if}
  {#if data?.failed.length}
    <p class="warn">Couldn't load: {data.failed.join(', ')}</p>
  {/if}
</Card>

<style>
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  h3 {
    margin: 14px 0 6px;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted);
  }

  .live,
  .recent {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .live a,
  .recent a {
    display: flex;
    gap: 12px;
    padding: 6px;
    margin: 0 -6px;
    border-radius: 10px;
  }

  .recent a {
    gap: 10px;
    padding: 4px 6px;
  }

  a:hover {
    background: var(--surface-hover);
  }

  .frame {
    position: relative;
    flex: none;
    width: 144px;
    height: 81px;
    border-radius: 6px;
    overflow: hidden;
    background: var(--surface-hover);
  }

  .frame.small {
    width: 112px;
    height: 63px;
  }

  .frame img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  .badge,
  .corner {
    position: absolute;
    padding: 1px 5px;
    border-radius: 4px;
    font-size: 0.68rem;
    font-weight: 600;
    line-height: 1.4;
  }

  .badge {
    top: 5px;
    left: 5px;
    background: var(--live);
    color: #fff;
  }

  .corner {
    bottom: 4px;
    background: rgb(0 0 0 / 0.75);
    color: #fff;
  }

  .corner.left {
    left: 5px;
  }

  .corner.right {
    right: 4px;
  }

  .text {
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 2px;
    min-width: 0;
  }

  .name {
    font-weight: 600;
    font-size: 0.9rem;
  }

  .title {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
    font-size: 0.82rem;
    line-height: 1.3;
  }

  .title.one {
    display: block;
    flex: 1;
    min-width: 0;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .meta {
    font-size: 0.75rem;
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .upcoming a {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 6px;
    margin: 0 -6px;
    border-radius: 8px;
  }

  .upcoming img,
  .noavatar {
    flex: none;
    width: 20px;
    height: 20px;
    border-radius: 50%;
  }

  .noavatar {
    display: grid;
    place-items: center;
    background: var(--border);
    font-size: 0.65rem;
    font-weight: 600;
  }

  .when {
    flex: none;
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .more {
    margin-top: 6px;
    padding: 4px 0;
    border: 0;
    background: none;
    color: var(--accent);
    font: inherit;
    font-size: 0.8rem;
    cursor: pointer;
  }

  .empty {
    margin: 6px 0;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .inline {
    color: var(--accent);
  }

  .note,
  .warn {
    margin: 10px 0 0;
    font-size: 0.75rem;
  }

  .note {
    color: var(--text-muted);
  }

  .warn {
    color: var(--warn);
  }
</style>
