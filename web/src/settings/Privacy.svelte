<script lang="ts">
  // Streaming privacy mode: when it turns on (OBS), and what each widget does then.
  import type { Cfg, PrivacyLevel, Settings } from '../lib/settings';

  let { privacy = $bindable(), widgets }: { privacy: Cfg['privacy']; widgets: Settings['widgets'] } = $props();

  const TRIGGERS = [
    ['streaming', 'Streaming'],
    ['recording', 'Recording'],
    ['virtualcam', 'Virtual camera'],
  ] as const;
  const LEVELS: Record<PrivacyLevel, string> = {
    public: 'Show',
    redact: 'Show with details removed',
    hide: 'Hide',
  };
  const title = (id: string) => id.charAt(0).toUpperCase() + id.slice(1);

  function toggleTrigger(t: (typeof TRIGGERS)[number][0], on: boolean): void {
    const set = new Set(privacy.obs.triggers ?? []);
    if (on) set.add(t);
    else set.delete(t);
    privacy.obs.triggers = TRIGGERS.map(([k]) => k).filter((k) => set.has(k));
  }

  function setLevel(id: string, value: string): void {
    if (value === '') delete privacy.widgets[id];
    else privacy.widgets[id] = value as PrivacyLevel;
  }
</script>

<h3>OBS</h3>
<p class="help">
  Privacy mode turns on by itself while OBS is live. The WebSocket password is under Secrets.
</p>
<label class="check"><input type="checkbox" bind:checked={privacy.obs.enabled} /> Watch OBS</label>
<div class="grid obs" class:off={!privacy.obs.enabled}>
  <label class="field">Host<input type="text" bind:value={privacy.obs.host} /></label>
  <label class="field">Port<input type="number" min="1" max="65535" bind:value={privacy.obs.port} /></label>
</div>
<div class="triggers" class:off={!privacy.obs.enabled}>
  <span>Turn on while:</span>
  {#each TRIGGERS as [key, label] (key)}
    <label class="check">
      <input
        type="checkbox"
        checked={privacy.obs.triggers?.includes(key)}
        onchange={(e) => toggleTrigger(key, e.currentTarget.checked)}
      />
      {label}
    </label>
  {/each}
</div>

<h3>Page</h3>
<label class="check"><input type="checkbox" bind:checked={privacy.showIndicator} /> Show "Privacy mode" in the header</label>
<label class="field hidden-as"
  >Hidden widgets
  <select bind:value={privacy.hiddenWidgets}>
    <option value="placeholder">Leave an empty card in their place</option>
    <option value="remove">Remove them from the page</option>
  </select>
</label>

<h3>Each widget in privacy mode</h3>
<table>
  <tbody>
    {#each widgets as w (w.id)}
      <tr>
        <td>{title(w.id)}</td>
        <td>
          <select value={privacy.widgets[w.id] ?? ''} onchange={(e) => setLevel(w.id, e.currentTarget.value)}>
            <option value="">Default: {LEVELS[w.privacy]}</option>
            {#each Object.entries(LEVELS) as [value, label] (value)}
              <option {value}>{label}</option>
            {/each}
          </select>
        </td>
      </tr>
    {/each}
  </tbody>
</table>

<style>
  h3 {
    margin: 20px 0 8px;
    font-size: 0.9rem;
  }

  h3:first-child {
    margin-top: 0;
  }

  .obs {
    margin-top: 10px;
  }

  .triggers {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 16px;
    margin-top: 12px;
    font-size: 0.85rem;
  }

  .triggers span {
    color: var(--text-muted);
  }

  .off {
    opacity: 0.45;
    pointer-events: none;
  }

  .hidden-as {
    max-width: 360px;
    margin-top: 12px;
  }

  table {
    width: 100%;
    max-width: 480px;
    border-collapse: collapse;
    font-size: 0.88rem;
  }

  td {
    padding: 4px 0;
  }

  td:first-child {
    width: 40%;
  }
</style>
