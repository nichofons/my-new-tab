<script lang="ts">
  // This Firefox profile's mode. Shown even when the rest of Settings is locked, so a profile set to "stream"
  // can always be switched back.
  import { profileMode, setProfileMode, type ProfileMode } from '../lib/profile';

  const OPTIONS: { value: ProfileMode; label: string; help: string }[] = [
    { value: 'auto', label: 'Automatic', help: 'Private while OBS is live, or when you click the shield.' },
    { value: 'stream', label: 'Streaming profile', help: 'Always private: tasks, calendar and personal bookmarks never show here.' },
    { value: 'everyday', label: 'Off-stream profile', help: 'Never private, even while you are live. Only for a profile that never appears on stream.' },
  ];

  let mode = $state(profileMode());

  async function pick(next: ProfileMode): Promise<void> {
    if (next === mode) return;
    await setProfileMode(next);
    location.reload(); // what this page may show has changed; open new tabs reload by themselves
  }
</script>

<section class="card profile" id="profile">
  <h2>This Firefox profile</h2>
  <p class="help">Each Firefox profile keeps its own choice. It isn't saved with the other settings.</p>
  <div class="options" role="radiogroup" aria-label="Privacy for this Firefox profile">
    {#each OPTIONS as o (o.value)}
      <label class="option" class:on={mode === o.value}>
        <input type="radio" name="profile" value={o.value} checked={mode === o.value} onchange={() => pick(o.value)} />
        <span class="text">
          <span class="label">{o.label}</span>
          <span class="sub">{o.help}</span>
        </span>
      </label>
    {/each}
  </div>
</section>

<style>
  .profile {
    margin-bottom: 20px;
  }

  .options {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px;
    margin-top: 12px;
  }

  .option {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    padding: 10px 12px;
    border: 1px solid var(--border);
    border-radius: 10px;
    cursor: pointer;
  }

  .option.on {
    border-color: color-mix(in srgb, var(--accent) 60%, var(--border));
    background: color-mix(in srgb, var(--accent) 8%, transparent);
  }

  .option input {
    margin-top: 3px;
    accent-color: var(--accent);
  }

  .text {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .label {
    font-weight: 600;
  }

  .sub {
    font-size: 0.8rem;
    color: var(--text-muted);
  }
</style>
