<script lang="ts">
  // Write-only secrets. The server says whether each is set; values are never shown or sent back.
  import { settingsApi, type SecretInfo, type Settings } from '../lib/settings';

  let { secrets, onsaved }: { secrets: SecretInfo[]; onsaved: (s: Settings) => void } = $props();

  let values = $state<Record<string, string>>({});
  let reveal = $state<Record<string, boolean>>({});
  let busy = $state<string | null>(null);
  let errors = $state<Record<string, string>>({});
  let done = $state<Record<string, string>>({});

  const groups = $derived(
    secrets.reduce<Record<string, SecretInfo[]>>((acc, s) => ((acc[s.group] ??= []).push(s), acc), {}),
  );

  async function store(key: string, value: string): Promise<void> {
    busy = key;
    errors[key] = '';
    done[key] = '';
    try {
      onsaved(await settingsApi.saveSecrets({ [key]: value }));
      values[key] = '';
      reveal[key] = false;
      done[key] = value ? 'Saved' : 'Cleared';
      setTimeout(() => (done[key] = ''), 2500);
    } catch (e) {
      errors[key] = e instanceof Error ? e.message : String(e);
    } finally {
      busy = null;
    }
  }
</script>

<p class="help">
  Stored in <code>.env</code> next to the server and used right away. Values can be replaced or cleared, but never
  read back from here.
</p>

{#each Object.entries(groups) as [group, list] (group)}
  <div class="sub">
    <h3>{group}</h3>
    {#each list as s (s.key)}
      <div class="secret">
        <div class="head">
          <span class="label">{s.label}</span>
          <code class="key">{s.key}</code>
          <span class="pill" class:set={s.set}>{s.set ? 'Set' : 'Not set'}</span>
          {#if done[s.key]}<span class="done">{done[s.key]}</span>{/if}
        </div>
        <form class="rowline" onsubmit={(e) => (e.preventDefault(), values[s.key]?.trim() && store(s.key, values[s.key]))}>
          <input
            type={reveal[s.key] ? 'text' : 'password'}
            autocomplete="off"
            spellcheck="false"
            placeholder={s.set ? 'Type a new value to replace it' : 'Paste it here'}
            bind:value={values[s.key]}
            aria-label="{group} {s.label}"
          />
          <button
            type="button"
            class="icon"
            title={reveal[s.key] ? 'Hide what you typed' : 'Show what you typed'}
            onclick={() => (reveal[s.key] = !reveal[s.key])}>{reveal[s.key] ? '◉' : '◎'}</button
          >
          <button class="btn small primary" disabled={busy === s.key || !values[s.key]?.trim()}>Save</button>
          <button
            type="button"
            class="btn small"
            disabled={busy === s.key || !s.set}
            onclick={() => confirm(`Clear ${s.key}?`) && store(s.key, '')}>Clear</button
          >
        </form>
        <p class="hint">
          {s.help}
          {#if s.url}<a class="ext" href={s.url} target="_blank" rel="noreferrer">Open ↗</a>{/if}
        </p>
        {#if errors[s.key]}<p class="error">{errors[s.key]}</p>{/if}
      </div>
    {/each}
  </div>
{/each}

<style>
  h3 {
    margin: 0 0 10px;
    font-size: 0.9rem;
  }

  .secret + .secret {
    margin-top: 14px;
  }

  .head {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 6px;
    font-size: 0.85rem;
  }

  .key {
    font-size: 0.72rem;
    color: var(--text-muted);
  }

  .pill {
    padding: 1px 8px;
    border-radius: 999px;
    background: var(--surface-hover);
    color: var(--text-muted);
    font-size: 0.7rem;
    font-weight: 600;
  }

  .pill.set {
    background: color-mix(in srgb, var(--ok) 18%, transparent);
    color: var(--ok);
  }

  .done {
    font-size: 0.75rem;
    color: var(--ok);
  }

  .hint {
    margin: 5px 0 0;
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .error {
    margin: 4px 0 0;
  }
</style>
