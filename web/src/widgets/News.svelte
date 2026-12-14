<script lang="ts">
  // News: an All tab with every feed's stories, one tab per group in config.json, plus a YouTube tab with new uploads and upcoming streams from your
  // channels (live ones are on the Live card). Opening a story marks it read; read stories fade.
  import Card from '../components/Card.svelte';
  import { SERVER, markNewsRead, type Story, type Widgets, type YouTubeVideo } from '../lib/api';
  import { connection } from '../lib/connection.svelte';
  import { load, save } from '../lib/storage';
  import { ago, duration, until } from '../lib/time';

  let { entry, youtube }: { entry: Widgets['news'] | undefined; youtube?: Widgets['youtube'] } = $props();

  const YT = 'YouTube';
  const ALL = 'All';
  const yt = $derived(youtube?.data);
  const videos = $derived(yt ? [...yt.upcoming, ...yt.recent] : []);
  const videoUrl = (v: YouTubeVideo) => `https://www.youtube.com/${v.short ? 'shorts/' : 'watch?v='}${v.id}`;
  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 60_000);
    return () => clearInterval(t);
  });

  const PAGE = 24; // stories (or videos) before "Show more": the card is about twice as tall as the others
  const TAB_KEY = 'news-tab';

  const groups = $derived(entry?.data?.tabs ?? []);
  // Every group's stories, newest first; a story in two groups shows once.
  const all = $derived.by(() => {
    const seen = new Set<string>();
    const stories = groups.flatMap((g) => g.stories).filter((s) => !seen.has(s.id) && !!seen.add(s.id));
    const time = (s: Story) => (s.published ? Date.parse(s.published) : 0);
    return { name: ALL, stories: stories.sort((a, b) => time(b) - time(a)) };
  });
  const tabs = $derived(groups.length > 1 ? [all, ...groups] : groups);
  const names = $derived([...tabs.map((t) => t.name), ...(yt?.channels.length ? [YT] : [])]);
  let chosen = $state<string | null>(null);
  load<string>(TAB_KEY).then((t) => (chosen ??= t));
  const onYouTube = $derived(chosen === YT && names.includes(YT));
  const tab = $derived(onYouTube ? undefined : (tabs.find((t) => t.name === chosen) ?? tabs[0]));

  let shown = $state(PAGE);
  let noImage = $state<Record<string, boolean>>({});

  function pick(name: string): void {
    chosen = name;
    shown = PAGE;
    save(TAB_KEY, name);
  }

  function setRead(ids: string[], read: boolean): void {
    const set = new Set(ids);
    // Show it at once; the server call is a best effort (the page may be navigating away).
    connection.patchWidget('news', (d) => ({
      ...d,
      tabs: d.tabs.map((t) => ({ ...t, stories: t.stories.map((s) => (set.has(s.id) ? { ...s, read } : s)) })),
    }));
    markNewsRead(ids, read).catch(() => {});
  }

  function opened(s: Story, e: MouseEvent): void {
    if (e.button <= 1 && !s.read) setRead([s.id], true); // left or middle click
  }

  const unread = (stories: Story[]) => stories.filter((s) => !s.read).length;
  const visible = $derived(tab?.stories.slice(0, shown) ?? []);
  const failing = $derived(entry?.data?.failing ?? []);
</script>

<Card title="News" updatedAt={entry?.updatedAt} error={entry?.error}>
  {#if names.length > 1}
    <div class="bar">
      <div class="tabs" role="tablist">
        {#each tabs as t (t.name)}
          <button role="tab" aria-selected={t.name === tab?.name} class:active={t.name === tab?.name} onclick={() => pick(t.name)}>
            {t.name}
          </button>
        {/each}
        {#if names.includes(YT)}
          <button role="tab" aria-selected={onYouTube} class:active={onYouTube} onclick={() => pick(YT)}>{YT}</button>
        {/if}
      </div>
      {#if tab && unread(tab.stories)}
        <button class="link" onclick={() => setRead(tab.stories.filter((s) => !s.read).map((s) => s.id), true)}>
          Mark all read
        </button>
      {/if}
    </div>
  {/if}

  {#if onYouTube}
    {#if videos.length}
      <ul>
        {#each videos.slice(0, shown) as v (v.id)}
          <li>
            <a href={videoUrl(v)} title={v.title}>
              {#if !noImage[v.id]}
                <img
                  src={SERVER + v.thumbnail}
                  alt=""
                  width="112"
                  height="63"
                  loading="lazy"
                  onerror={() => (noImage[v.id] = true)}
                />
              {:else}
                <span class="noimg">{v.channel.slice(0, 1)}</span>
              {/if}
              <span class="text">
                <span class="title">{v.title}</span>
                <span class="meta">
                  {v.channel}&nbsp;·
                  {#if v.status === 'upcoming'}<span class="soon">live {until(v.scheduledStart, now)}</span>
                  {:else}{ago(Date.parse(v.published) / 1000, now)}{#if v.short}&nbsp;· Short{:else if v.duration}&nbsp;· {duration(v.duration)}{/if}{/if}
                </span>
              </span>
            </a>
          </li>
        {/each}
      </ul>
      {#if videos.length > shown}
        <button class="more" onclick={() => (shown += PAGE)}>Show more ({videos.length - shown})</button>
      {/if}
    {:else}
      <p class="empty">No new uploads lately.</p>
    {/if}
    {#if yt?.setupNeeded}
      <p class="failing">
        Live and upcoming streams need a YouTube API key: add one in
        <a class="inline" href="./settings.html#secrets">Settings</a>.
      </p>
    {/if}
    {#if yt?.unknown.length}<p class="failing">Not found on YouTube: {yt.unknown.join(', ')}</p>{/if}
  {:else if !entry?.data}
    <p class="empty">Loading news…</p>
  {:else if !tab?.stories.length}
    <p class="empty">No stories. Add feeds under "news" in config.json.</p>
  {:else}
    <ul>
      {#each visible as s (s.id)}
        <li class:read={s.read}>
          <a href={s.url} title={s.summary || s.title} onclick={(e) => opened(s, e)} onauxclick={(e) => opened(s, e)}>
            {#if s.image && !noImage[s.id]}
              <img
                src={SERVER + s.image}
                alt=""
                width="112"
                height="63"
                loading="lazy"
                onerror={() => (noImage[s.id] = true)}
              />
            {:else}
              <span class="noimg">{s.source.slice(0, 1)}</span>
            {/if}
            <span class="text">
              <span class="title">{s.title}</span>
              <span class="meta">
                {s.source}{#if s.published}&nbsp;· {ago(Date.parse(s.published) / 1000)}{/if}
              </span>
            </span>
          </a>
        </li>
      {/each}
    </ul>
    {#if tab.stories.length > shown}
      <button class="more" onclick={() => (shown += PAGE)}>Show more ({tab.stories.length - shown})</button>
    {/if}
  {/if}

  {#if failing.length}
    <p class="failing">Couldn't reach {failing.join(', ')} · showing earlier stories</p>
  {/if}
</Card>

<style>
  .bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin: -4px 0 12px;
  }

  button {
    font: inherit;
    color: inherit;
    background: none;
    border: none;
    padding: 0;
    cursor: pointer;
  }

  .tabs {
    display: flex;
    gap: 4px;
  }

  .tabs button {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 12px;
    border-radius: 999px;
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  .tabs button:hover {
    color: var(--text);
  }

  .tabs button.active {
    background: var(--surface-hover);
    color: var(--text);
  }

  .link {
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .link:hover {
    color: var(--text);
  }

  ul {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 4px 16px;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  a {
    display: flex;
    gap: 12px;
    padding: 6px;
    margin: 0 -6px;
    border-radius: 10px;
  }

  a:hover {
    background: var(--surface-hover);
  }

  img,
  .noimg {
    flex: none;
    width: 112px;
    height: 63px;
    border-radius: 6px;
    object-fit: cover;
    background: var(--surface-hover);
  }

  .noimg {
    display: grid;
    place-items: center;
    color: var(--text-muted);
    font-weight: 600;
  }

  .text {
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 3px;
    min-width: 0;
  }

  .title {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
    font-size: 0.9rem;
    line-height: 1.3;
  }

  .meta {
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .read .title {
    color: var(--text-muted);
  }

  .read img {
    opacity: 0.5;
  }

  .more {
    display: block;
    width: 100%;
    margin-top: 10px;
    padding: 7px;
    border-radius: 8px;
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  .more:hover {
    background: var(--surface-hover);
    color: var(--text);
  }

  .empty {
    margin: 10px 0;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .soon {
    color: var(--accent);
  }

  .inline {
    color: var(--accent);
  }

  .failing {
    margin: 10px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
