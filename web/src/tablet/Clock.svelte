<script lang="ts">
  let now = $state(new Date());
  $effect(() => {
    const t = setInterval(() => (now = new Date()), 1000);
    return () => clearInterval(t);
  });
  const time = $derived(now.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }));
  const date = $derived(now.toLocaleDateString([], { weekday: 'long', month: 'long', day: 'numeric' }));
</script>

<div class="clock">
  <div class="time">{time}</div>
  <div class="date">{date}</div>
</div>

<style>
  .clock { margin: auto; text-align: center; }
  .time { font-size: clamp(28px, 22vw, 96px); font-weight: 300; line-height: 1; font-variant-numeric: tabular-nums; }
  .date { margin-top: 6px; font-size: clamp(12px, 6vw, 22px); color: var(--muted); }
</style>
