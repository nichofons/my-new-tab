<script lang="ts">
  // What's coming up: the rest of today, then the next few days, from new-tab's calendars.
  // While you're live, new-tab leaves out calendars not marked safe for streaming; this tile says so.
  import type { ClientData } from './client.svelte';

  let { data }: { data: ClientData } = $props();

  const COLORS = ['#7aa2f7', '#e0af68', '#73c991', '#f7768e', '#bb9af7', '#2ac3de'];

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 60_000);
    return () => clearInterval(t);
  });

  const cal = $derived(data.widgets.calendar);
  const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const days = $derived.by(() => {
    const today = iso(new Date(now));
    return (cal?.data?.days ?? [])
      .filter((d) => d.date >= today)
      .map((d) => ({
        date: d.date,
        today: d.date === today,
        events: d.events.filter((e) => e.allDay || new Date(e.end).getTime() > now),
      }))
      .filter((d) => d.events.length || d.today);
  });
  const label = (date: string, today: boolean) => {
    if (today) return 'Today';
    const [y, m, d] = date.split('-').map(Number);
    const day = new Date(y, m - 1, d);
    const tomorrow = new Date(now + 86_400_000);
    if (iso(tomorrow) === date) return 'Tomorrow';
    return day.toLocaleDateString([], { weekday: 'long', month: 'short', day: 'numeric' });
  };
  const time = (s: string) => new Date(s).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  const happening = (e: { start: string; end: string; allDay?: boolean }) =>
    !e.allDay && new Date(e.start).getTime() <= now && new Date(e.end).getTime() > now;
</script>

{#if cal?.hidden}
  <p class="note">Schedule hidden while you're live</p>
{:else if !cal?.data}
  <p class="note">{cal?.error ? "Couldn't read your calendars" : 'No calendar'}</p>
{:else}
  <div class="list">
    {#each days as d (d.date)}
      <div class="day" class:today={d.today}>{label(d.date, d.today)}</div>
      {#if d.events.length === 0}
        <div class="none">Nothing else today</div>
      {/if}
      {#each d.events as e, i (i)}
        <div class="ev" class:now={happening(e)}>
          <span class="bar" style:background={COLORS[e.calendar % COLORS.length]}></span>
          <span class="when">{e.allDay ? 'All day' : time(e.start)}</span>
          <span class="title">{e.title}</span>
        </div>
      {/each}
    {/each}
    {#if cal.data.hiddenCalendars}<div class="none">{cal.data.hiddenCalendars} calendar(s) hidden while live</div>{/if}
  </div>
{/if}

<style>
  .note { margin: auto; color: var(--muted); text-align: center; }
  .list { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 3px; }
  .day { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); margin: 6px 2px 1px; }
  .day:first-child { margin-top: 0; }
  .day.today { color: var(--accent); }
  .ev { display: flex; align-items: center; gap: 7px; padding: 5px 6px; border-radius: 7px; background: var(--surface); min-height: 28px; }
  .ev.now { outline: 1px solid var(--accent); }
  .bar { width: 3px; align-self: stretch; border-radius: 2px; flex: none; }
  .when { font-size: 12px; color: var(--muted); width: 58px; flex: none; font-variant-numeric: tabular-nums; }
  .title { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .none { font-size: 12px; color: var(--muted); padding: 2px 6px; }
</style>
