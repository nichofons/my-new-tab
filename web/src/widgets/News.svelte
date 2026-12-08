<script lang="ts">
  // News: one tab per group in config.json. Opening a story marks it read; read stories fade.
  import Card from '../components/Card.svelte';
  import { SERVER, markNewsRead, type Story, type Widgets } from '../lib/api';
  import { connection } from '../lib/connection.svelte';
  import { load, save } from '../lib/storage';
  import { ago } from '../lib/time';

  let { entry }: { entry: Widgets['news'] | undefined } = $props();

  const PAGE = 12;
  const TAB_KEY = 'news-tab';

  const tabs = $derived(entry?.data?.tabs ?? []);
  let chosen = $state<string | null>(null);
  load<string>(TAB_KEY).then((t) => (chosen ??= t));
  const tab = $derived(tabs.find((t) => t.name === chosen) ?? tabs[0]);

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

<Card title="News" wide updatedAt={entry?.updatedAt} error={entry?.error}>
  {#if tabs.length > 1}
    <div class="bar">
      <div class="tabs" role="tablist">
        {#each tabs as t (t.name)}
          <button role="tab" aria-selected={t === tab} class:active={t === tab} onclick={() => pick(t.name)}>
            {t.name}
            {#if unread(t.stories)}<span class="count">{unread(t.stories)}</span>{/if}
          </button>
        {/each}
      </div>
      {#if tab && unread(tab.stories)}
        <button class="link" onclick={() => setRead(tab.stories.filter((s) => !s.read).map((s) => s.id), true)}>
          Mark all read
        </button>
      {/if}
    </div>
  {/if}

  {#if !entry?.data}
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

  .count {
    min-width: 18px;
    padding: 0 5px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--accent) 25%, transparent);
    color: var(--accent);
    font-size: 0.7rem;
    font-weight: 600;
    text-align: center;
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

  .failing {
    margin: 10px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
