<script lang="ts">
  // Now, today's high and low, and the next few hours. The city is left out while you're live.
  import WeatherIcon from '../components/WeatherIcon.svelte';
  import type { ClientData } from './client.svelte';

  let { data }: { data: ClientData } = $props();
  const w = $derived(data.widgets.weather?.data);
  const deg = (n: number) => Math.round(n) + '°';
  const hour = (s: string) => new Date(s).toLocaleTimeString([], { hour: 'numeric' });
</script>

{#if !w}
  <p class="note">{data.widgets.weather?.hidden ? 'Hidden while live' : 'No weather yet'}</p>
{:else}
  <div class="now">
    <WeatherIcon icon={w.current.icon} isDay={w.current.isDay} size={52} />
    <div>
      <div class="temp">{deg(w.current.temperature)}</div>
      <div class="desc">{w.current.description}</div>
    </div>
    {#if w.daily[0]}
      <div class="hilo"><span>{deg(w.daily[0].high)}</span><span>{deg(w.daily[0].low)}</span></div>
    {/if}
  </div>
  <div class="meta">
    {#if w.location}{w.location} · {/if}feels {deg(w.current.feelsLike)}
  </div>
  <div class="hours">
    {#each w.hourly.slice(0, 6) as h (h.time)}
      <div class="h">
        <span class="t">{hour(h.time)}</span>
        <WeatherIcon icon={h.icon} isDay={h.isDay} size={22} />
        <span class="v">{deg(h.temperature)}</span>
        {#if h.precipitationChance >= 20}<span class="rain">{h.precipitationChance}%</span>{/if}
      </div>
    {/each}
  </div>
{/if}

<style>
  .note { margin: auto; color: var(--muted); }
  .now { display: flex; align-items: center; gap: 10px; }
  .temp { font-size: 34px; font-weight: 300; line-height: 1; }
  .desc { font-size: 13px; color: var(--muted); }
  .hilo { margin-left: auto; display: flex; flex-direction: column; align-items: flex-end; font-size: 14px; }
  .hilo span:last-child { color: var(--muted); }
  .meta { font-size: 12px; color: var(--muted); margin: 4px 2px 6px; }
  .hours { flex: 1; display: grid; grid-template-columns: repeat(6, 1fr); gap: 4px; align-items: end; }
  .h { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 4px 0; border-radius: 7px; background: var(--surface); }
  .t { font-size: 11px; color: var(--muted); }
  .v { font-size: 13px; font-weight: 600; }
  .rain { font-size: 10px; color: var(--rain); }
</style>
