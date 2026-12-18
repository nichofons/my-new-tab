<script lang="ts">
  // This week from your calendars, as a strip of seven days under the header. Today is wider and shows times,
  // places and what's on now; the other days list their events briefly. Days already over are dimmed.
  import type { Widgets } from '../lib/api';

  let { entry }: { entry: Widgets['calendar'] | undefined } = $props();

  type Day = { date: string; events: NonNullable<Widgets['calendar']['data']>['days'][number]['events'] };

  // One colour per calendar, in the order their addresses were given.
  const COLORS = ['var(--accent)', '#e0af68', '#73c991', '#f7768e', '#bb9af7', '#2ac3de'];

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 60_000);
    return () => clearInterval(t);
  });

  const iso = (d: Date) =>
    `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const local = (date: string) => {
    const [y, m, d] = date.split('-').map(Number);
    return new Date(y, m - 1, d);
  };

  const data = $derived(entry?.data);
  const today = $derived(iso(new Date(now)));
  // Without data (hidden while streaming, or not loaded yet) the dates still show, Monday first.
  const days = $derived.by((): Day[] => {
    if (data?.days.length) return data.days;
    const d = new Date(now);
    d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
    return Array.from({ length: 7 }, (_, i) => ({ date: iso(new Date(d.getFullYear(), d.getMonth(), d.getDate() + i)), events: [] }));
  });

  function time(iso: string): string {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: 'numeric', minute: d.getMinutes() ? '2-digit' : undefined });
  }
  const span = (start: string, end: string) => (start === end ? time(start) : `${time(start)} – ${time(end)}`);
  const past = (end: string) => Date.parse(end) <= now;
  const ongoing = (start: string, end: string) => Date.parse(start) <= now && now < Date.parse(end);
  const color = (i: number) => COLORS[i % COLORS.length];
</script>

<section class="week" aria-label="This week">
  {#each days as day (day.date)}
    {@const d = local(day.date)}
    {@const isToday = day.date === today}
    <div class="day" class:today={isToday} class:over={day.date < today}>
      <h2>
        {#if isToday}
          <span class="label">Today</span>
          {d.toLocaleDateString([], { weekday: 'long', month: 'short', day: 'numeric' })}
        {:else}
          {d.toLocaleDateString([], { weekday: 'short' })}
          <span class="num">{d.getDate()}</span>
        {/if}
      </h2>

      {#if entry?.hidden}
        {#if isToday}<p class="note">Hidden while streaming</p>{/if}
      {:else if isToday && data?.setupNeeded}
        <p class="note">
          Show your Google Calendar here: paste its secret iCal address in
          <a href="./settings.html#secrets">Settings</a>.
        </p>
      {:else}
        <ul>
          {#each day.events as e, i (i)}
            {#if e.allDay}
              <li class="allday" style:--cal={color(e.calendar)} title={e.title}>{e.title}</li>
            {:else if isToday}
              <li
                class="timed"
                class:past={past(e.end)}
                class:now={ongoing(e.start, e.end)}
                style:--cal={color(e.calendar)}
                title={[e.title, e.location].filter(Boolean).join('\n')}
              >
                <span class="when">{span(e.start, e.end)}</span>
                <span class="what">
                  <span class="title">{e.title}</span>
                  {#if e.location}<span class="where">{e.location}</span>{/if}
                </span>
                {#if ongoing(e.start, e.end)}<span class="badge">now</span>{/if}
              </li>
            {:else}
              <li class="brief" style:--cal={color(e.calendar)} title="{span(e.start, e.end)} · {e.title}">
                <span class="when">{time(e.start)}</span>
                <span class="title">{e.title}</span>
              </li>
            {/if}
          {/each}
        </ul>
        {#if isToday && data && !day.events.length}<p class="note">Nothing scheduled</p>{/if}
      {/if}
    </div>
  {/each}
</section>
{#if data?.failed.length && !entry?.hidden}
  <p class="failed">Couldn't read {data.failed.join(', ')} · showing the rest</p>
{/if}

<style>
  .week {
    display: grid;
    /* Today gets three times the room of any other day. */
    grid-auto-flow: column;
    grid-auto-columns: minmax(0, 1fr);
    gap: var(--gap);
  }

  .day {
    min-width: 0;
    min-height: 170px;
    max-height: 300px;
    overflow-y: auto;
    scrollbar-width: thin;
    padding: 12px 12px 14px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
  }

  .day.today {
    grid-column: span 3;
    container-type: inline-size;
    padding: 14px 18px 16px;
    border-color: color-mix(in srgb, var(--accent) 45%, var(--border));
  }

  .day.over {
    opacity: 0.55;
  }

  h2 {
    margin: 0 0 10px;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .num {
    margin-left: 2px;
    color: var(--text);
  }

  .today h2 {
    color: var(--text);
  }

  .label {
    margin-right: 6px;
    color: var(--accent);
  }

  ul {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    min-width: 0;
    font-size: 0.8rem;
    line-height: 1.3;
  }

  .allday {
    padding: 3px 8px;
    border-radius: 6px;
    background: color-mix(in srgb, var(--cal) 22%, transparent);
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .brief {
    display: flex;
    flex-direction: column;
    padding-left: 8px;
    border-left: 2px solid var(--cal);
  }

  .brief .when {
    font-size: 0.7rem;
    color: var(--text-muted);
  }

  .brief .title {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .timed {
    display: grid;
    grid-template-columns: 9.5em minmax(0, 1fr) auto;
    align-items: baseline;
    gap: 12px;
    padding: 6px 10px;
    border-left: 3px solid var(--cal);
    border-radius: 0 8px 8px 0;
    font-size: 0.88rem;
  }

  .timed .when {
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .what {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  .what .title,
  .where {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .where {
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  /* A narrow today (half a screen): the time goes above the title instead of beside it. */
  @container (max-width: 480px) {
    .timed {
      grid-template-columns: minmax(0, 1fr) auto;
      row-gap: 1px;
    }

    .timed .when {
      grid-column: 1 / -1;
      font-size: 0.75rem;
    }
  }

  .timed.past {
    opacity: 0.45;
  }

  .timed.now {
    background: color-mix(in srgb, var(--cal) 12%, transparent);
  }

  .badge {
    padding: 1px 7px;
    border-radius: 999px;
    background: var(--cal);
    color: var(--bg);
    font-size: 0.65rem;
    font-weight: 700;
    text-transform: uppercase;
  }

  .note {
    margin: 4px 0 0;
    font-size: 0.82rem;
    color: var(--text-muted);
  }

  .note a {
    color: var(--accent);
  }

  .failed {
    margin: 8px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }

  /* A narrow page: today keeps its extra room, the other days just get narrow. */
  @media (max-width: 900px) {
    .week {
      grid-auto-flow: row;
      grid-auto-columns: auto;
    }

    .day.today {
      grid-column: auto;
    }

    .day:not(.today) {
      min-height: 0;
    }
  }
</style>
