<script lang="ts">
  // Settings: secrets (write-only, saved one at a time) and config.json (edited here, saved together).
  // The server applies both at once; open new tabs reload by themselves.
  import ProfileMode from './ProfileMode.svelte';
  import { profileMode } from '../lib/profile';
  import { HttpError, openEvents } from '../lib/api';
  import { saveConfig, settingsApi, type Cfg, type Settings } from '../lib/settings';
  import StartServer from '../components/StartServer.svelte';
  import Anki from './Anki.svelte';
  import Calendar from './Calendar.svelte';
  import Bookmarks from './Bookmarks.svelte';
  import News from './News.svelte';
  import Privacy from './Privacy.svelte';
  import RawJson from './RawJson.svelte';
  import Search from './Search.svelte';
  import Secrets from './Secrets.svelte';
  import StringList from './StringList.svelte';
  import Weather from './Weather.svelte';

  type Status = 'loading' | 'ready' | 'locked' | 'offline';

  let status = $state<Status>('loading');
  let settings = $state<Settings | null>(null);
  let draft = $state<Cfg | null>(null);
  let savedJson = $state('');
  let saving = $state(false);
  let errors = $state<string[]>([]);
  let savedAt = $state<number | null>(null);

  const dirty = $derived(draft !== null && JSON.stringify(draft) !== savedJson);
  const zones = Intl.supportedValuesOf('timeZone');

  const SECTIONS = [
    ['secrets', 'Secrets'],
    ['general', 'General'],
    ['weather', 'Weather'],
    ['search', 'Search'],
    ['bookmarks', 'Bookmarks'],
    ['news', 'News'],
    ['twitch', 'Twitch'],
    ['youtube', 'YouTube'],
    ['calendar', 'Calendar'],
    ['anki', 'Anki'],
    ['privacy', 'Privacy'],
    ['advanced', 'Advanced'],
  ] as const;

  function useConfig(s: Settings): void {
    settings = s;
    draft = structuredClone(s.config) as Cfg;
    savedJson = JSON.stringify(draft);
  }

  async function load(): Promise<void> {
    try {
      useConfig(await settingsApi.get());
      status = 'ready';
    } catch (e) {
      status = e instanceof HttpError && e.status === 423 ? 'locked' : 'offline';
    }
  }

  async function save(): Promise<void> {
    if (!draft) return;
    saving = true;
    errors = [];
    try {
      const result = await saveConfig($state.snapshot(draft) as Cfg);
      if ('ok' in result) {
        useConfig(result.ok);
        savedAt = Date.now();
      } else {
        errors = result.errors;
      }
    } catch (e) {
      errors = [e instanceof HttpError && e.status === 423 ? 'Privacy mode is on: settings are locked.' : String(e)];
    } finally {
      saving = false;
    }
  }

  function discard(): void {
    draft = JSON.parse(savedJson);
    errors = [];
  }

  load();
  openEvents(
    (info) => {
      if (info.active) status = 'locked'; // hide everything at once; an unsaved draft stays in memory
      else if (status === 'locked') load();
    },
    () => {},
    () => {
      if (!dirty) load(); // saved somewhere else
    },
  );
</script>

<svelte:window onbeforeunload={(e) => dirty && e.preventDefault()} />

<datalist id="zones">
  {#each zones as z (z)}<option value={z}></option>{/each}
</datalist>

<div class="settings page">
  <header>
    <a class="back" href="./index.html">← New tab</a>
    <h1>Settings</h1>
  </header>

  <ProfileMode />

  {#if status === 'loading'}
    <p class="state">Loading…</p>
  {:else if status === 'offline'}
    <div class="state">
      <p>The server isn't reachable. Start it, then try again.</p>
      <button class="btn" onclick={load}>Try again</button>
      <StartServer onstarted={async () => (await load(), status !== 'offline')} />
    </div>
  {:else if status === 'locked'}
    <div class="state">
      {#if profileMode() === 'stream'}
        <p><strong>This is your streaming profile.</strong> The other settings stay hidden here; change them from another profile.</p>
      {:else}
        <p><strong>Privacy mode is on.</strong> Settings stay hidden while you're live.</p>
      {/if}
    </div>
  {:else if settings && draft}
    <div class="layout">
      <nav>
        {#each SECTIONS as [id, label] (id)}<a href="#{id}">{label}</a>{/each}
      </nav>

      <div class="sections">
        {#if settings.file !== 'config.json'}
          <p class="note">
            You're using the example settings. Saving creates your own <code>config.json</code>.
          </p>
        {/if}

        <section id="secrets" class="card">
          <h2>Secrets</h2>
          <Secrets secrets={settings.secrets.filter((s) => s.key !== 'CALENDAR_ICS_URLS')} onsaved={(s) => (settings = { ...settings!, secrets: s.secrets })} />
        </section>

        <section id="general" class="card">
          <h2>General</h2>
          <label class="field zone"
            >Your time zone (decides what "today" means for tasks)
            <input type="text" list="zones" bind:value={draft.timezone} />
          </label>
        </section>

        <section id="weather" class="card">
          <h2>Weather</h2>
          <Weather bind:weather={draft.weather} />
        </section>

        <section id="search" class="card">
          <h2>Search</h2>
          <Search bind:search={draft.search} />
        </section>

        <section id="bookmarks" class="card">
          <h2>Bookmarks</h2>
          <Bookmarks bind:groups={draft.bookmarks} />
        </section>

        <section id="news" class="card">
          <h2>News</h2>
          <News bind:news={draft.news} />
        </section>

        <section id="twitch" class="card">
          <h2>Twitch</h2>
          <p class="help">
            Login names (the part after twitch.tv/), or paste channel links. The client ID and secret are under Secrets.
          </p>
          <StringList bind:items={draft.twitch.channels} placeholder="Add a channel" />
        </section>

        <section id="youtube" class="card">
          <h2>YouTube</h2>
          <p class="help">
            Handles like @SomeChannel, channel IDs (UC…), or paste channel links. A channel can be in both lists.
          </p>
          <h3>Uploads</h3>
          <p class="help">New videos from these show in the News card's YouTube tab.</p>
          <StringList bind:items={draft.youtube.channels} placeholder="Add a channel" />
          <h3>Live streams</h3>
          <p class="help">
            These are checked for live streams (on the Live card) and upcoming ones (in the YouTube tab). Needs the
            API key under Secrets.
          </p>
          <StringList bind:items={draft.youtube.liveChannels} placeholder="Add a channel" />
          <div class="grid yt">
            <label class="field"
              >Show uploads from the last (hours)<input
                type="number"
                min="1"
                max="336"
                bind:value={draft.youtube.recentHours}
              /></label
            >
          </div>
          <label class="check"><input type="checkbox" bind:checked={draft.youtube.shorts} /> Include Shorts</label>
        </section>

        <section id="calendar" class="card">
          <h2>Calendar</h2>
          <p class="help">
            Your events from the three days before today to the three days after, in a strip under the clock. Add each calendar by its secret iCal address:
            <a href="https://calendar.google.com/calendar/r/settings">Google Calendar</a> → Settings → your calendar → Integrate calendar → Secret address in iCal format.
          </p>
          <label class="check"><input type="checkbox" bind:checked={draft.calendar.holidays} /> Show US holidays</label>
          <Calendar bind:safeOnStream={draft.calendar.safeOnStream} bind:busyOnStream={draft.calendar.busyOnStream} />
        </section>

        <section id="anki" class="card">
          <h2>Anki</h2>
          <Anki bind:anki={draft.anki} />
        </section>

        <section id="privacy" class="card">
          <h2>Privacy mode</h2>
          <Privacy bind:privacy={draft.privacy} widgets={settings.widgets} />
        </section>

        <section id="advanced" class="card">
          <h2>Advanced</h2>
          <RawJson config={draft} onapply={(c) => (draft = c)} />
        </section>
      </div>
    </div>

    {#if dirty || errors.length || savedAt}
      <div class="savebar" class:bad={errors.length}>
        <div class="msg">
          {#if errors.length}
            <strong>Not saved:</strong>
            <ul>
              {#each errors as e (e)}<li>{e}</li>{/each}
            </ul>
          {:else if dirty}
            Unsaved changes
          {:else}
            <span class="ok">Saved · applied to the new tab</span>
          {/if}
        </div>
        {#if dirty}
          <button class="btn" onclick={discard} disabled={saving}>Discard</button>
          <button class="btn primary" onclick={save} disabled={saving}>{saving ? 'Saving…' : 'Save'}</button>
        {:else}
          <button class="icon" title="Close" onclick={() => ((savedAt = null), (errors = []))}>✕</button>
        {/if}
      </div>
    {/if}
  {/if}
</div>

<style>
  #youtube h3 {
    margin: 22px 0 4px;
    font-size: 0.95rem;
    font-weight: 600;
  }

  .yt {
    margin: 14px 0 10px;
    max-width: 260px;
    grid-template-columns: 1fr;
  }

  .page {
    max-width: 1040px;
    margin: 0 auto;
    padding: 32px 32px 120px;
  }

  header {
    display: flex;
    align-items: baseline;
    gap: 20px;
    margin-bottom: 24px;
  }

  h1 {
    margin: 0;
    font-size: 1.6rem;
    font-weight: 600;
  }

  .back {
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  .back:hover {
    color: var(--text);
  }

  .layout {
    display: grid;
    grid-template-columns: 150px 1fr;
    gap: 28px;
    align-items: start;
  }

  nav {
    position: sticky;
    top: 24px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  nav a {
    padding: 6px 10px;
    border-radius: 8px;
    color: var(--text-muted);
    font-size: 0.88rem;
  }

  nav a:hover {
    background: var(--surface-hover);
    color: var(--text);
  }

  .sections {
    display: flex;
    flex-direction: column;
    gap: var(--gap);
    min-width: 0;
  }

  section {
    scroll-margin-top: 20px;
  }

  .note {
    margin: 0;
    padding: 10px 14px;
    border-radius: 10px;
    background: color-mix(in srgb, var(--accent) 12%, transparent);
    font-size: 0.85rem;
  }

  .zone {
    max-width: 360px;
  }

  .state {
    padding: 40px 0;
    color: var(--text-muted);
  }

  .savebar {
    position: fixed;
    left: 50%;
    bottom: 20px;
    transform: translateX(-50%);
    display: flex;
    align-items: center;
    gap: 10px;
    width: min(720px, calc(100% - 32px));
    padding: 10px 12px 10px 18px;
    border: 1px solid var(--border);
    border-radius: 12px;
    background: var(--surface);
    box-shadow: 0 10px 30px rgb(0 0 0 / 0.45);
    font-size: 0.88rem;
  }

  .savebar.bad {
    border-color: color-mix(in srgb, var(--p1) 60%, var(--border));
  }

  .msg {
    flex: 1;
    min-width: 0;
  }

  .msg ul {
    margin: 4px 0 0;
    padding-left: 18px;
    color: var(--p1);
    font-size: 0.82rem;
  }

  .ok {
    color: var(--ok);
  }

  @media (max-width: 760px) {
    .layout {
      grid-template-columns: 1fr;
    }

    nav {
      display: none;
    }
  }
</style>
