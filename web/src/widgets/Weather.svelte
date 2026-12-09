<script lang="ts">
  // Current weather, compact, for the header next to the clock.
  import WeatherIcon from '../components/WeatherIcon.svelte';
  import type { Widgets } from '../lib/api';
  import { round } from '../lib/format';
  import { ago } from '../lib/time';

  let { entry }: { entry: Widgets['weather'] | undefined } = $props();

  const w = $derived(entry?.data);
  const today = $derived(w?.daily[0]);
  const deg = $derived(w?.units.temperature.replace(/[CF]$/, '') ?? '°');
  const tip = $derived(
    [w?.location, entry?.error ? `Couldn't refresh · from ${ago(entry.updatedAt)}` : ''].filter(Boolean).join(' · '),
  );
</script>

{#if w}
  <div class="weather" class:stale={!!entry?.error} title={tip}>
    <WeatherIcon icon={w.current.icon} isDay={w.current.isDay} size={52} />
    <div class="temp">{round(w.current.temperature)}{deg}</div>
    <div class="summary">
      <div class="desc">{w.current.description}</div>
      <div class="muted">
        Feels like {round(w.current.feelsLike)}{deg}{#if today}&nbsp;· H {round(today.high)}{deg} L {round(today.low)}{deg}{/if}
      </div>
    </div>
  </div>
{/if}

<style>
  .weather {
    display: flex;
    align-items: center;
    gap: 14px;
  }

  .stale {
    opacity: 0.6;
  }

  .temp {
    font-size: 3rem;
    font-weight: 200;
    line-height: 1;
  }

  .desc {
    font-size: 1.05rem;
  }

  .muted {
    font-size: 0.82rem;
    color: var(--text-muted);
    white-space: nowrap;
  }
</style>
