<script lang="ts">
  // The whole config as JSON, for sections without a form yet (tasks, Anki) or bulk edits.
  import type { Cfg } from '../lib/settings';

  let { config, onapply }: { config: Cfg; onapply: (c: Cfg) => void } = $props();

  let text = $state('');
  let open = $state(false);
  let error = $state('');

  function show(): void {
    text = JSON.stringify(config, null, 2);
    error = '';
    open = true;
  }

  function apply(): void {
    try {
      const parsed = JSON.parse(text);
      if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) throw new Error('Expected an object');
      onapply(parsed as Cfg);
      open = false;
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<p class="help">
  Everything in <code>config.json</code>, including sections that don't have a form yet. Applying puts it in the
  forms above; it's checked and written when you save.
</p>
{#if open}
  <textarea bind:value={text} rows="24" spellcheck="false" aria-label="config.json"></textarea>
  {#if error}<p class="error">Not valid JSON: {error}</p>{/if}
  <div class="rowline actions">
    <button class="btn primary" onclick={apply}>Apply to the forms</button>
    <button class="btn" onclick={() => (open = false)}>Cancel</button>
  </div>
{:else}
  <button class="btn" onclick={show}>Edit as JSON</button>
{/if}

<style>
  textarea {
    font-family: ui-monospace, 'Cascadia Code', Consolas, monospace !important;
    font-size: 0.8rem !important;
    line-height: 1.45;
    resize: vertical;
  }

  .actions {
    margin-top: 8px;
  }
</style>
