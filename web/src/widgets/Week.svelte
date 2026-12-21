<script lang="ts">
  // Your calendars from three days ago to three days ahead, as a strip of seven days under the header. Today is wider: all-day events on
  // the left, and on the right a timetable of the day that scrolls, starting an hour before now. The other days
  // list their events briefly. Days already over are dimmed.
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
  // Without data (hidden while streaming, or not loaded yet) the dates still show, today in the middle.
  const days = $derived.by((): Day[] => {
    if (data?.days.length) return data.days;
    const d = new Date(now);
    return Array.from({ length: 7 }, (_, i) => ({ date: iso(new Date(d.getFullYear(), d.getMonth(), d.getDate() + i - 3)), events: [] }));
  });

  function time(iso: string): string {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: 'numeric', minute: d.getMinutes() ? '2-digit' : undefined });
  }
  const span = (start: string, end: string) => (start === end ? time(start) : `${time(start)} – ${time(end)}`);
  const past = (end: string) => Date.parse(end) <= now;
  const ongoing = (start: string, end: string) => Date.parse(start) <= now && now < Date.parse(end);
  const color = (i: number) => COLORS[i % COLORS.length];

  // ---- today's timetable ----
  const HOUR = 44; // px per hour
  type Placed = { e: Day['events'][number]; top: number; height: number; lane: number; lanes: number };

  /** Today's timed events as blocks on the timetable; overlapping ones share the width side by side. */
  function place(date: string, events: Day['events']): Placed[] {
    const dayStart = local(date).getTime();
    const dayEnd = dayStart + 24 * 3_600_000;
    const timed = events
      .filter((e) => !e.allDay)
      .map((e) => {
        const s = Math.max(Date.parse(e.start), dayStart);
        const f = Math.min(Math.max(Date.parse(e.end), s + 30 * 60_000), dayEnd); // at least half an hour tall, to be readable
        return { e, s, f };
      })
      .sort((a, b) => a.s - b.s || b.f - a.f);
    const out: Placed[] = [];
    let group: Placed[] = [];
    let groupEnd = -Infinity;
    let laneEnds: number[] = [];
    const close = () => {
      for (const p of group) p.lanes = laneEnds.length;
      group = [];
      laneEnds = [];
    };
    for (const { e, s, f } of timed) {
      if (s >= groupEnd) close();
      let lane = laneEnds.findIndex((end) => end <= s);
      if (lane < 0) lane = laneEnds.push(f) - 1;
      else laneEnds[lane] = f;
      groupEnd = Math.max(groupEnd, f);
      const p = { e, top: ((s - dayStart) / 3_600_000) * HOUR, height: ((f - s) / 3_600_000) * HOUR, lane, lanes: 1 };
      group.push(p);
      out.push(p);
    }
    close();
    return out;
  }

  const hourLabel = (h: number) => new Date(2000, 0, 1, h).toLocaleTimeString([], { hour: 'numeric' });
  const nowTop = $derived.by(() => {
    const d = new Date(now);
    return (d.getHours() + d.getMinutes() / 60) * HOUR;
  });

  // Each new timetable starts an hour before now; after that it stays where you scroll it.
  function startNearNow(el: HTMLElement): void {
    el.scrollTop = Math.max(0, nowTop - HOUR);
  }
</script>

<section class="week" aria-label="Calendar, three days either side of today">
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
          <a href="./settings.html#calendar">Settings → Calendar</a>.
        </p>
      {:else if isToday}
        {@const allDay = day.events.filter((e) => e.allDay)}
        {@const timed = day.events.filter((e) => !e.allDay)}
        {@const placed = place(day.date, day.events)}
        <div class="split">
          <div class="daily">
            {#if allDay.length || timed.length}
              <ul>
                {#each allDay as e, i (i)}
                  <li class="allday" style:--cal={color(e.calendar)} title={e.title}>{e.title}</li>
                {/each}
                <!-- The timetable's events again, as a list: easier to read at a glance. -->
                {#each timed as e, i (i)}
                  <li class="brief" class:past={past(e.end)} style:--cal={color(e.calendar)} title="{span(e.start, e.end)} · {e.title}">
                    <span class="when">{span(e.start, e.end)}</span>
                    <span class="title">{e.title}</span>
                  </li>
                {/each}
              </ul>
            {/if}
            {#if data?.hiddenCalendars}
              <p class="note">
                {data.hiddenCalendars === 1 ? '1 calendar' : `${data.hiddenCalendars} calendars`} hidden while streaming
              </p>
            {/if}
          </div>

          <div class="timetable" use:startNearNow aria-label="Today's timetable">
            <div class="hours" style:height="{24 * HOUR}px">
              {#each { length: 24 } as _, h (h)}
                <div class="hour" style:top="{h * HOUR}px"><span>{h ? hourLabel(h) : ''}</span></div>
              {/each}
              {#each placed as p, i (i)}
                <div
                  class="event"
                  class:past={past(p.e.end)}
                  class:now={ongoing(p.e.start, p.e.end)}
                  class:short={p.height < 34}
                  style:--cal={color(p.e.calendar)}
                  style:top="{p.top}px"
                  style:height="{p.height - 2}px"
                  style:left="calc(var(--axis) + (100% - var(--axis)) * {p.lane / p.lanes})"
                  style:width="calc((100% - var(--axis)) / {p.lanes} - 3px)"
                  title={[span(p.e.start, p.e.end), p.e.title, p.e.location].filter(Boolean).join('\n')}
                >
                  <span class="title">{p.e.title}</span>
                  <span class="when">{span(p.e.start, p.e.end)}{p.e.location ? ` · ${p.e.location}` : ''}</span>
                </div>
              {/each}
              <div class="nowline" style:top="{nowTop}px"></div>
            </div>
          </div>
        </div>
      {:else}
        <ul>
          {#each day.events as e, i (i)}
            {#if e.allDay}
              <li class="allday" style:--cal={color(e.calendar)} title={e.title}>{e.title}</li>
            {:else}
              <li class="brief" style:--cal={color(e.calendar)} title="{span(e.start, e.end)} · {e.title}">
                <span class="when">{time(e.start)}</span>
                <span class="title">{e.title}</span>
              </li>
            {/if}
          {/each}
        </ul>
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

  .brief.past {
    opacity: 0.45;
  }

  .brief .title {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  /* Today: all-day events on the left, the timetable on the right. */
  .day.today {
    display: flex;
    flex-direction: column;
    height: 300px;
    max-height: none;
    overflow: hidden;
  }

  .split {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); /* all day 40%, timetable 60% */
    gap: 16px;
  }

  .daily {
    min-width: 0;
    overflow-y: auto;
    scrollbar-width: thin;
  }

  .timetable {
    --axis: 46px;
    min-width: 0;
    overflow-y: auto;
    scrollbar-width: thin;
    border-left: 1px solid var(--border);
  }

  .hours {
    position: relative;
  }

  .hour {
    position: absolute;
    left: 0;
    right: 0;
    border-top: 1px solid color-mix(in srgb, var(--border) 70%, transparent);
  }

  .hour:first-child {
    border-top: none;
  }

  .hour span {
    position: absolute;
    left: 11px;
    bottom: 4px; /* sits just above its hour line */
    line-height: 1;
    font-size: 0.66rem;
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }

  .event {
    position: absolute;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    padding: 3px 7px;
    border-left: 3px solid var(--cal);
    border-radius: 0 6px 6px 0;
    background: color-mix(in srgb, var(--cal) 20%, var(--surface));
    font-size: 0.78rem;
    line-height: 1.25;
  }

  .event .title {
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .event .when {
    font-size: 0.7rem;
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* A short event: time beside the title, on one line. */
  .event.short {
    flex-direction: row;
    align-items: baseline;
    gap: 6px;
    padding-block: 1px;
  }

  .event.past {
    opacity: 0.45;
  }

  .event.now {
    background: color-mix(in srgb, var(--cal) 34%, var(--surface));
    box-shadow: 0 0 0 1px color-mix(in srgb, var(--cal) 60%, transparent);
  }

  .nowline {
    position: absolute;
    left: 0; /* full width, like the hour lines */
    right: 0;
    height: 2px;
    margin-top: -1px;
    background: #3a3f4d; /* a gray just a shade stronger than the hour lines */
    pointer-events: none;
  }

  .nowline::before {
    content: '';
    position: absolute;
    left: 0;
    top: -3px;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: inherit;
  }

  /* A narrow today (half a screen): all-day events above the timetable. */
  @container (max-width: 480px) {
    .split {
      grid-template-columns: minmax(0, 1fr);
      grid-template-rows: auto minmax(0, 1fr);
      gap: 8px;
    }

    .daily {
      max-height: 64px;
    }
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
