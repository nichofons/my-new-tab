<script lang="ts">
  // Small inline SVG weather icons. Keys come from the server (server/widgets/weather.py, WMO table).
  let { icon, isDay = true, size = 24 }: { icon: string; isDay?: boolean; size?: number } = $props();
</script>

<svg
  class="wx"
  width={size}
  height={size}
  viewBox="0 0 32 32"
  fill="none"
  stroke-width="2"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
>
  {#if icon === 'clear'}
    {#if isDay}
      <circle cx="16" cy="16" r="6" class="sun" />
      <g class="sun-ray">
        <path d="M16 3v3M16 26v3M3 16h3M26 16h3M6.8 6.8l2.1 2.1M23.1 23.1l2.1 2.1M6.8 25.2l2.1-2.1M23.1 8.9l2.1-2.1" />
      </g>
    {:else}
      <path d="M21 20.5A9 9 0 0 1 11.5 8a9 9 0 1 0 9.5 12.5Z" class="moon" />
    {/if}
  {:else if icon === 'partly'}
    {#if isDay}
      <circle cx="12" cy="12" r="5" class="sun" />
      <path d="M12 3v2M3 12h2M5.6 5.6l1.4 1.4M18.4 5.6 17 7" class="sun-ray" />
    {:else}
      <path d="M15 14A6 6 0 0 1 8.5 5.5 6 6 0 1 0 15 14Z" class="moon" />
    {/if}
    <path d="M10 26h13a5 5 0 0 0 0-10 7 7 0 0 0-13.4 2A4 4 0 0 0 10 26Z" class="cloud" />
  {:else}
    <!-- cloud base for every other condition -->
    <path
      d={icon === 'cloudy' || icon === 'fog'
        ? 'M9 23h15a5.5 5.5 0 0 0 0-11 8 8 0 0 0-15.3 2.5A4.3 4.3 0 0 0 9 23Z'
        : 'M9 19h15a5 5 0 0 0 0-10 7.5 7.5 0 0 0-14.4 2.3A3.9 3.9 0 0 0 9 19Z'}
      class="cloud"
    />
    {#if icon === 'fog'}
      <path d="M6 27h20M9 30h14" class="fog" />
    {:else if icon === 'drizzle'}
      <path d="M11 23v1.5M16 24v1.5M21 23v1.5M13.5 27.5V29M18.5 27.5V29" class="rain" />
    {:else if icon === 'rain'}
      <path d="M11 22l-1.5 4M16 22l-1.5 4M21 22l-1.5 4M13.5 27l-1 2.5M18.5 27l-1 2.5" class="rain" />
    {:else if icon === 'sleet'}
      <path d="M11 22l-1.5 4M21 22l-1.5 4" class="rain" />
      <path d="M16 23.5v4M14.3 25.5h3.4" class="snow" />
    {:else if icon === 'snow'}
      <path d="M11 22v4M9.3 24h3.4M21 22v4M19.3 24h3.4M16 26v4M14.3 28h3.4" class="snow" />
    {:else if icon === 'thunder'}
      <path d="M17 20l-3.5 5.5h4L14 31" class="bolt" />
    {/if}
  {/if}
</svg>

<style>
  .wx {
    flex: none;
  }
  .sun {
    stroke: #f2c14e;
    fill: color-mix(in srgb, #f2c14e 25%, transparent);
  }
  .sun-ray {
    stroke: #f2c14e;
  }
  .moon {
    stroke: #c9cfe8;
    fill: color-mix(in srgb, #c9cfe8 15%, transparent);
  }
  .cloud {
    stroke: #b4bbcc;
    fill: var(--surface, #1e2027);
  }
  .rain {
    stroke: #6ea8fe;
  }
  .snow {
    stroke: #e8f1ff;
  }
  .fog {
    stroke: #8b90a0;
  }
  .bolt {
    stroke: #f2c14e;
  }
</style>
