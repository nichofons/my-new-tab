<script lang="ts">
  // Twitch: whichever of your channels are live, as profile pictures in a green ring (hover for the stream).
  // The page only shows this card while someone is live (or while Twitch still needs setting up).
  import Card from '../components/Card.svelte';
  import { SERVER, type Widgets } from '../lib/api';
  import { compactCount, uptime } from '../lib/time';

  let { entry }: { entry: Widgets['twitch'] | undefined } = $props();

  const data = $derived(entry?.data);
  const live = $derived(data?.channels.filter((c) => c.live) ?? []);

  let now = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(t);
  });

  let broken = $state<Record<string, boolean>>({});
  const url = (login: string) => `https://www.twitch.tv/${login}`;
</script>

<Card title="Twitch" updatedAt={entry?.updatedAt} error={entry?.error}>
  {#if data?.setupNeeded}
    <p class="empty">
      To see who's live, register a free app at
      <a class="inline" href="https://dev.twitch.tv/console/apps">dev.twitch.tv</a> and add its client ID and secret in
      <a class="inline" href="./settings.html#secrets">Settings</a>.
    </p>
  {:else}
    <ul class="faces">
      {#each live as c (c.login)}
        <li>
          <a
            href={url(c.login)}
            title="{c.name} · {c.game || 'live'} · {compactCount(c.viewers)} watching · {uptime(c.startedAt, now)}&#10;{c.title}"
          >
            {#if c.avatar && !broken['a' + c.login]}
              <img src={SERVER + c.avatar} alt={c.name} width="56" height="56" onerror={() => (broken['a' + c.login] = true)} />
            {:else}
              <span class="letter">{c.name.slice(0, 1).toUpperCase()}</span>
            {/if}
          </a>
        </li>
      {/each}
    </ul>
  {/if}

  {#if data?.unknown.length}
    <p class="warn">Not found on Twitch: {data.unknown.join(', ')}</p>
  {/if}
</Card>

<style>
  .faces {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
  }

  .faces a {
    display: block;
    width: 56px;
    height: 56px;
    border-radius: 50%;
    /* a thin, muted green ring: live */
    box-shadow:
      0 0 0 1.5px var(--surface),
      0 0 0 3px color-mix(in srgb, #2ecc71 55%, var(--surface));
    transition: transform 0.12s;
  }

  .faces a:hover {
    transform: scale(1.07);
  }

  .faces img,
  .faces .letter {
    width: 100%;
    height: 100%;
    border-radius: 50%;
    object-fit: cover;
  }

  .faces .letter {
    display: grid;
    place-items: center;
    background: var(--surface-hover);
    font-weight: 600;
  }

  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .empty {
    margin: 6px 0;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .inline {
    color: var(--accent);
  }

  .warn {
    margin: 10px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
