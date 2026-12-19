<script lang="ts">
  // Who's live right now: your Twitch and YouTube channels from new-tab's lists, most viewers first.
  import { withToken, type ClientData } from './client.svelte';

  let { data }: { data: ClientData } = $props();

  type Row = { key: string; name: string; avatar?: string; what: string; viewers: number; site: 'twitch' | 'youtube' };

  const rows = $derived.by((): Row[] => {
    const out: Row[] = [];
    const tw = data.widgets.twitch?.data;
    for (const c of tw?.channels ?? []) {
      if (c.live) out.push({ key: 't' + c.login, name: c.name, avatar: withToken(c.avatar), what: c.game || c.title, viewers: c.viewers, site: 'twitch' });
    }
    const yt = data.widgets.youtube?.data;
    const avatars = new Map((yt?.channels ?? []).map((c) => [c.id, c.avatar]));
    for (const v of yt?.live ?? []) {
      out.push({ key: 'y' + v.id, name: v.channel, avatar: withToken(avatars.get(v.channelId)), what: v.title, viewers: v.viewers ?? 0, site: 'youtube' });
    }
    return out.sort((a, b) => b.viewers - a.viewers);
  });
  const offline = $derived((data.widgets.twitch?.data?.channels.length ?? 0) - rows.filter((r) => r.site === 'twitch').length);
  const fmt = (n: number) => (n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1) + 'k' : String(n));
</script>

<div class="head">Live now <span>{rows.length}</span></div>
{#if rows.length === 0}
  <p class="empty">Nobody you follow is live</p>
{:else}
  <ul>
    {#each rows as r (r.key)}
      <li>
        {#if r.avatar}<img src={r.avatar} alt="" />{:else}<span class="ph"></span>{/if}
        <div class="txt">
          <div class="name"><i class={r.site}></i>{r.name}</div>
          <div class="what">{r.what}</div>
        </div>
        <div class="viewers">{fmt(r.viewers)}</div>
      </li>
    {/each}
  </ul>
{/if}
{#if offline > 0}<div class="foot">{offline} offline</div>{/if}

<style>
  .head { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); margin: 0 2px 4px; }
  .head span { color: var(--live); margin-left: 4px; }
  ul { list-style: none; margin: 0; padding: 0; flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
  li { display: flex; align-items: center; gap: 8px; padding: 4px 6px; border-radius: 8px; background: var(--surface); }
  img, .ph { width: 32px; height: 32px; border-radius: 50%; flex: none; background: var(--border); }
  .txt { min-width: 0; flex: 1; }
  .name { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: flex; align-items: center; gap: 5px; }
  .name i { width: 7px; height: 7px; border-radius: 50%; flex: none; }
  .name i.twitch { background: #a970ff; }
  .name i.youtube { background: #ff4e45; }
  .what { font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .viewers { font-size: 12px; font-weight: 600; color: var(--live); font-variant-numeric: tabular-nums; }
  .empty { margin: auto; color: var(--muted); }
  .foot { font-size: 11px; color: var(--muted); text-align: right; margin-top: 3px; }
</style>
