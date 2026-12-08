<script lang="ts">
  import Card from '../components/Card.svelte';
  import WeatherIcon from '../components/WeatherIcon.svelte';
  import type { Widgets } from '../lib/api';
  import { clockLabel, dayLabel, hourLabel, round } from '../lib/format';

  let { entry }: { entry: Widgets['weather'] | undefined } = $props();

  const w = $derived(entry?.data);
  const today = $derived(w?.daily[0]);
  const deg = $derived(w?.units.temperature.replace(/[CF]$/, '') ?? '°');

  // Shared scale for the 7-day temperature bars.
  const weekLow = $derived(Math.min(...(w?.daily.map((d) => d.low) ?? [0])));
  const weekHigh = $derived(Math.max(...(w?.daily.map((d) => d.high) ?? [1])));
  const pct = (t: number) => ((t - weekLow) / Math.max(1, weekHigh - weekLow)) * 100;
</script>

<Card title={w?.location ? `Weather · ${w.location}` : 'Weather'} updatedAt={entry?.updatedAt} error={entry?.error} wide>
  {#if w && today}
    <div class="now">
      <WeatherIcon icon={w.current.icon} isDay={w.current.isDay} size={64} />
      <div class="temp">{round(w.current.temperature)}{deg}</div>
      <div class="summary">
        <div class="desc">{w.current.description}</div>
        <div class="muted">
          Feels like {round(w.current.feelsLike)}{deg} · H {round(today.high)}{deg} L {round(today.low)}{deg}
        </div>
      </div>
      <div class="rain" class:wet={today.precipitationChance >= 40}>
        <span class="rain-pct">{today.precipitationChance}%</span>
        <span class="muted">chance of rain</span>
      </div>
    </div>

    <div class="facts muted">
      <span>Wind {round(w.current.windSpeed)} {w.units.wind}</span>
      <span>Humidity {w.current.humidity}%</span>
      <span>Sunrise {clockLabel(today.sunrise)}</span>
      <span>Sunset {clockLabel(today.sunset)}</span>
    </div>

    <ol class="hours">
      {#each w.hourly as h (h.time)}
        <li>
          <span class="muted">{hourLabel(h.time)}</span>
          <WeatherIcon icon={h.icon} isDay={h.isDay} size={22} />
          <span>{round(h.temperature)}{deg}</span>
          <span class="drop" class:dry={h.precipitationChance < 20}>{h.precipitationChance}%</span>
        </li>
      {/each}
    </ol>

    <ol class="days">
      {#each w.daily as d (d.date)}
        <li title={d.description}>
          <span class="day">{dayLabel(d.date, today.date)}</span>
          <WeatherIcon icon={d.icon} size={20} />
          <span class="drop" class:dry={d.precipitationChance < 20}>{d.precipitationChance}%</span>
          <span class="lo muted">{round(d.low)}{deg}</span>
          <span class="bar"><span style:left="{pct(d.low)}%" style:right="{100 - pct(d.high)}%"></span></span>
          <span class="hi">{round(d.high)}{deg}</span>
        </li>
      {/each}
    </ol>
  {:else}
    <p class="muted">Waiting for the first forecast…</p>
  {/if}
</Card>

<style>
  .muted {
    color: var(--text-muted);
  }

  .now {
    display: flex;
    align-items: center;
    gap: 16px;
  }

  .temp {
    font-size: 3rem;
    font-weight: 300;
    line-height: 1;
  }

  .desc {
    font-size: 1.1rem;
  }

  .summary .muted {
    font-size: 0.85rem;
  }

  .rain {
    margin-left: auto;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    font-size: 0.8rem;
  }

  .rain-pct {
    font-size: 1.5rem;
    color: var(--text-muted);
  }

  .rain.wet .rain-pct {
    color: var(--rain);
  }

  .facts {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 16px;
    margin: 12px 0 16px;
    font-size: 0.8rem;
  }

  ol {
    list-style: none;
    margin: 0;
    padding: 0;
  }

  .hours {
    display: grid;
    grid-template-columns: repeat(12, minmax(44px, 1fr));
    gap: 4px;
    overflow-x: auto;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 12px;
  }

  .hours li {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    font-size: 0.8rem;
  }

  .drop {
    color: var(--rain);
    font-size: 0.75rem;
  }

  .drop.dry {
    color: var(--text-muted);
    opacity: 0.6;
  }

  .days li {
    display: grid;
    grid-template-columns: 3.5rem 24px 2.5rem 2.5rem 1fr 2.5rem;
    align-items: center;
    gap: 8px;
    padding: 3px 0;
    font-size: 0.9rem;
  }

  .lo,
  .hi {
    text-align: right;
  }

  .bar {
    position: relative;
    height: 4px;
    border-radius: 2px;
    background: var(--surface-hover);
  }

  .bar span {
    position: absolute;
    top: 0;
    bottom: 0;
    border-radius: 2px;
    background: linear-gradient(90deg, #6ea8fe, #f2c14e);
  }
</style>
