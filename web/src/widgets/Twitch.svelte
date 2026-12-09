<script lang="ts">
  // Twitch: your channels from config.json. Live ones get a preview frame; offline ones a small chip.
  import Card from '../components/Card.svelte';
  import { SERVER, type Widgets } from '../lib/api';
  import { compactCount, uptime } from '../lib/time';

  let { entry }: { entry: Widgets['twitch'] | undefined } = $props();

  const data = $derived(entry?.data);
  const live = $derived(data?.channels.filter((c) => c.live) ?? []);
  const offline = $derived(data?.channels.filter((c) => !c.live) ?? []);
  // Changes with each server update, so the browser fetches a fresh preview frame.
  const bust = $derived(Math.floor(entry?.updatedAt ?? 0));

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(t);
  });

  let broken = $state<Record<string, boolean>>({});
  const url = (login: string) => `https://www.twitch.tv/${login}`;
</script>

<Card title="Twitch" updatedAt={entry?.updatedAt} error={entry?.error}>
  {#if !data}
    <p class="empty">Loading channels…</p>
  {:else if data.setupNeeded}
    <p class="empty">
      To see who's live, register a free app at
      <a class="inline" href="https://dev.twitch.tv/console/apps">dev.twitch.tv</a>, put its
      <code>TWITCH_CLIENT_ID</code> and <code>TWITCH_CLIENT_SECRET</code> in <code>.env</code>, then restart the server.
    </p>
  {:else if !data.channels.length}
    <p class="empty">No channels. Add login names under "twitch" → "channels" in config.json.</p>
  {:else}
    {#if live.length}
      <ul class="live">
        {#each live as c (c.login)}
          <li>
            <a href={url(c.login)} title={c.title}>
              <span class="frame">
                {#if c.thumbnail && !broken['t' + c.login]}
                  <img
                    src="{SERVER}{c.thumbnail}?t={bust}"
                    alt=""
                    width="144"
                    height="81"
                    onerror={() => (broken['t' + c.login] = true)}
                  />
                {/if}
                <span class="badge">LIVE</span>
                <span class="viewers">{compactCount(c.viewers)}</span>
              </span>
              <span class="text">
                <span class="name">{c.name}</span>
                <span class="title">{c.title}</span>
                <span class="meta">{c.game}{#if c.game && c.startedAt}&nbsp;· {/if}{uptime(c.startedAt, now)}</span>
              </span>
            </a>
          </li>
        {/each}
      </ul>
    {:else}
      <p class="empty">Nobody's live right now.</p>
    {/if}

    {#if offline.length}
      <ul class="offline">
        {#each offline as c (c.login)}
          <li>
            <a href={url(c.login)} title="{c.name} · offline">
              {#if c.avatar && !broken['a' + c.login]}
                <img
                  src={SERVER + c.avatar}
                  alt=""
                  width="20"
                  height="20"
                  loading="lazy"
                  onerror={() => (broken['a' + c.login] = true)}
                />
              {:else}
                <span class="noavatar">{c.name.slice(0, 1)}</span>
              {/if}
              {c.name}
            </a>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}

  {#if data?.unknown.length}
    <p class="warn">Not found on Twitch: {data.unknown.join(', ')}</p>
  {/if}
</Card>

<style>
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .live {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .live a {
    display: flex;
    gap: 12px;
    padding: 6px;
    margin: 0 -6px;
    border-radius: 10px;
  }

  .live a:hover {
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

  .frame img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  .badge,
  .viewers {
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

  .viewers {
    bottom: 5px;
    left: 5px;
    background: rgb(0 0 0 / 0.7);
    color: #fff;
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

  .meta {
    font-size: 0.75rem;
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .offline {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 12px;
  }

  .offline a {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 3px 10px 3px 3px;
    border-radius: 999px;
    background: var(--surface-hover);
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .offline a:hover {
    color: var(--text);
  }

  .offline img,
  .noavatar {
    width: 20px;
    height: 20px;
    border-radius: 50%;
    filter: grayscale(1);
    opacity: 0.7;
  }

  .offline a:hover img {
    filter: none;
    opacity: 1;
  }

  .noavatar {
    display: grid;
    place-items: center;
    background: var(--border);
    font-size: 0.65rem;
    font-weight: 600;
  }

  .empty {
    margin: 6px 0;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .inline {
    color: var(--accent);
  }

  code {
    font-size: 0.8rem;
    color: var(--text);
  }

  .warn {
    margin: 10px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
