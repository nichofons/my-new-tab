<script lang="ts">
  // Weather location: search a place name (Open-Meteo, through the server) or type coordinates.
  import { settingsApi, type Cfg, type Place } from '../lib/settings';

  let { weather = $bindable() }: { weather: Cfg['weather'] } = $props();

  let query = $state('');
  let results = $state<Place[] | null>(null);
  let searching = $state(false);
  let failed = $state('');

  async function search(): Promise<void> {
    if (query.trim().length < 2) return;
    searching = true;
    failed = '';
    try {
      results = await settingsApi.geocode(query.trim());
    } catch (e) {
      failed = e instanceof Error ? e.message : String(e);
      results = null;
    } finally {
      searching = false;
    }
  }

  function pick(p: Place): void {
    weather.name = p.name;
    weather.latitude = p.latitude;
    weather.longitude = p.longitude;
    weather.timezone = p.timezone;
    results = null;
    query = '';
  }
</script>

<form class="rowline" onsubmit={(e) => (e.preventDefault(), search())}>
  <input type="text" bind:value={query} placeholder="Find a place, e.g. Portland" aria-label="Find a place" />
  <button class="btn" disabled={searching || query.trim().length < 2}>{searching ? 'Searching…' : 'Search'}</button>
</form>
{#if failed}<p class="error">{failed}</p>{/if}
{#if results}
  <ul class="results">
    {#each results as p (p.latitude + ',' + p.longitude)}
      <li>
        <button onclick={() => pick(p)}>
          <strong>{p.name}</strong> <span>{p.region} · {p.latitude.toFixed(2)}, {p.longitude.toFixed(2)}</span>
        </button>
      </li>
    {:else}
      <li class="none">No places found.</li>
    {/each}
  </ul>
{/if}

<div class="grid fields">
  <label class="field">Name shown<input type="text" bind:value={weather.name} /></label>
  <label class="field">Latitude<input type="number" step="any" bind:value={weather.latitude} /></label>
  <label class="field">Longitude<input type="number" step="any" bind:value={weather.longitude} /></label>
  <label class="field">Time zone<input type="text" list="zones" bind:value={weather.timezone} /></label>
  <label class="field"
    >Temperature
    <select bind:value={weather.units.temperature}>
      <option value="fahrenheit">°F</option>
      <option value="celsius">°C</option>
    </select>
  </label>
  <label class="field"
    >Wind
    <select bind:value={weather.units.wind}>
      <option value="mph">mph</option>
      <option value="kmh">km/h</option>
      <option value="ms">m/s</option>
      <option value="kn">knots</option>
    </select>
  </label>
  <label class="field"
    >Rain
    <select bind:value={weather.units.precipitation}>
      <option value="inch">inches</option>
      <option value="mm">mm</option>
    </select>
  </label>
</div>

<style>
  .results {
    margin: 8px 0 0;
    padding: 4px;
    list-style: none;
    border: 1px solid var(--border);
    border-radius: 8px;
  }

  .results button {
    width: 100%;
    padding: 6px 8px;
    border: none;
    border-radius: 6px;
    background: none;
    text-align: left;
    font-size: 0.85rem;
  }

  .results button:hover {
    background: var(--surface-hover);
  }

  .results span,
  .none {
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .none {
    padding: 6px 8px;
  }

  .fields {
    margin-top: 14px;
  }
</style>
