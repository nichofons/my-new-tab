<script lang="ts">
  // Runs entirely in the page, so it works with or without the server.
  let now = $state(new Date());
  $effect(() => {
    const id = setInterval(() => (now = new Date()), 1000);
    return () => clearInterval(id);
  });

  const time = $derived(now.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }));
  const date = $derived(
    now.toLocaleDateString([], { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }),
  );
</script>

<div class="clock">
  <div class="time">{time}</div>
  <div class="date">{date}</div>
</div>

<style>
  .time {
    font-size: 4rem;
    font-weight: 200;
    line-height: 1;
    letter-spacing: -0.02em;
    font-variant-numeric: tabular-nums;
  }

  .date {
    margin-top: 8px;
    color: var(--text-muted);
  }
</style>
