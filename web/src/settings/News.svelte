<script lang="ts">
  // News tabs, each with its feeds.
  import { move, type Cfg } from '../lib/settings';

  let { news = $bindable() }: { news: Cfg['news'] } = $props();
</script>

<p class="help">Any RSS or Atom feed works. A feed listed in two tabs is fetched once.</p>

{#each news.tabs as tab, t (t)}
  <div class="sub">
    <div class="rowline">
      <input type="text" class="tabname" bind:value={tab.name} placeholder="Tab name" aria-label="Tab name" />
      <button class="icon" title="Move up" disabled={t === 0} onclick={() => move(news.tabs, t, t - 1)}>↑</button>
      <button class="icon" title="Move down" disabled={t === news.tabs.length - 1} onclick={() => move(news.tabs, t, t + 1)}
        >↓</button
      >
      <button
        class="icon danger"
        title="Remove tab"
        onclick={() => (!tab.feeds.length || confirm(`Remove the "${tab.name}" tab and its feeds?`)) && news.tabs.splice(t, 1)}
        >✕</button
      >
    </div>
    <div class="feeds">
      {#each tab.feeds as feed, f (f)}
        <div class="rowline">
          <input type="text" class="name" bind:value={feed.name} placeholder="Name" aria-label="Feed name" />
          <input type="url" bind:value={feed.url} placeholder="https://example.com/feed" aria-label="Feed URL" />
          <button class="icon danger" title="Remove feed" onclick={() => tab.feeds.splice(f, 1)}>✕</button>
        </div>
      {/each}
      <button class="btn small add" onclick={() => tab.feeds.push({ name: '', url: '' })}>+ Feed</button>
    </div>
  </div>
{/each}
<button class="btn small add" onclick={() => news.tabs.push({ name: 'New tab', feeds: [] })}>+ Tab</button>

<div class="grid limits">
  <label class="field">Stories kept per tab<input type="number" min="1" max="500" bind:value={news.maxPerTab} /></label>
  <label class="field">Drop stories older than (days)<input type="number" min="1" bind:value={news.maxAgeDays} /></label>
</div>

<style>
  .tabname {
    font-weight: 600;
  }

  .feeds {
    margin: 8px 0 0 18px;
  }

  .name {
    flex: 0 0 34%;
  }

  .limits {
    margin-top: 14px;
  }
</style>
