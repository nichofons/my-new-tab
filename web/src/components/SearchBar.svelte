<script lang="ts">
  // Header search: Enter searches your engine (or opens an address); "!bang" sends it to another site.
  // Ctrl+Enter or Alt+Enter opens the result in a new tab. Type "!" to see the bangs.
  import { bangMatches, ENGINES, resolve, type Bang, type SearchConfig } from '../lib/search';

  let { config }: { config: SearchConfig | undefined } = $props();

  const cfg = $derived<SearchConfig>(config ?? { engine: 'google', bangs: {} });
  const engineName = $derived(ENGINES[cfg.engine]?.name ?? 'Google');

  let text = $state('');
  let input: HTMLInputElement;
  let open = $state(true); // bang list allowed; Esc closes it until you type again
  let pick = $state(-1);

  // The word being typed, when it's a bang: "lofi !y" → "y".
  const typingBang = $derived(text.match(/(?:^|\s)!([^\s!]*)$/)?.[1]);
  const matches = $derived(open && typingBang !== undefined ? bangMatches(typingBang, cfg.bangs) : []);
  const target = $derived(resolve(text, cfg));
  // Only worth pointing out when it isn't the usual engine.
  const via = $derived(target && target.via !== engineName ? target.via : '');

  function complete(b: Bang): void {
    text = text.replace(/!([^\s!]*)$/, `!${b.key} `);
    pick = -1;
    input.focus();
  }

  function go(newTab: boolean): void {
    if (!target) return;
    if (newTab) {
      window.open(target.url, '_blank', 'noopener');
      text = '';
    } else {
      location.href = target.url;
    }
  }

  function onkeydown(e: KeyboardEvent): void {
    if (matches.length && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
      const n = matches.length;
      pick = e.key === 'ArrowDown' ? (pick + 1) % n : (pick - 1 + n) % n;
    } else if (matches.length && (e.key === 'Tab' || (e.key === 'Enter' && pick >= 0))) {
      complete(matches[Math.max(0, pick)]);
    } else if (e.key === 'Enter') {
      go(e.ctrlKey || e.altKey || e.metaKey);
    } else if (e.key === 'Escape') {
      if (matches.length) open = false;
      else if (text) text = '';
      else input.blur();
      e.stopPropagation(); // don't also close panels on the page
    } else {
      return;
    }
    e.preventDefault();
  }
</script>

<div class="search">
  <svg class="glass" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
    <circle cx="11" cy="11" r="7" />
    <path d="m20 20-3.5-3.5" />
  </svg>
  <input
    bind:this={input}
    bind:value={text}
    type="search"
    placeholder="Search {engineName} or type an address"
    aria-label="Search the web"
    autocomplete="off"
    spellcheck="false"
    oninput={() => ((open = true), (pick = -1))}
    {onkeydown}
    onblur={() => (pick = -1)}
  />
  {#if via}<span class="via">{via}</span>{/if}

  {#if matches.length}
    <ul class="bangs" role="listbox" aria-label="Bangs">
      {#each matches as b, i (b.key)}
        <li role="option" aria-selected={i === pick}>
          <button type="button" tabindex="-1" class:on={i === pick} onmousedown={(e) => (e.preventDefault(), complete(b))}>
            <span class="key">!{b.key}</span>
            <span class="name">{b.name}</span>
          </button>
        </li>
      {/each}
    </ul>
  {/if}
</div>

<style>
  .search {
    position: relative;
    display: flex;
    align-items: center;
    width: 100%;
    max-width: 640px;
    height: 46px;
    padding: 0 14px;
    gap: 10px;
    border: 1px solid var(--border);
    border-radius: 23px;
    background: var(--surface);
    transition: border-color 0.15s;
  }

  .search:focus-within {
    border-color: color-mix(in srgb, var(--accent) 55%, var(--border));
  }

  .glass {
    flex: none;
    fill: none;
    stroke: var(--text-muted);
    stroke-width: 2;
    stroke-linecap: round;
  }

  input {
    flex: 1;
    min-width: 0;
    height: 100%;
    border: 0;
    outline: 0;
    background: none;
    color: var(--text);
    font: inherit;
    font-size: 1rem;
  }

  input::placeholder {
    color: var(--text-muted);
  }

  input::-webkit-search-cancel-button {
    display: none;
  }

  .via {
    flex: none;
    padding: 2px 9px;
    border-radius: 10px;
    background: color-mix(in srgb, var(--accent) 16%, transparent);
    color: var(--accent);
    font-size: 0.78rem;
  }

  .bangs {
    position: absolute;
    z-index: 20;
    top: calc(100% + 6px);
    left: 0;
    right: 0;
    margin: 0;
    padding: 6px;
    list-style: none;
    border: 1px solid var(--border);
    border-radius: 12px;
    background: var(--surface);
    box-shadow: 0 10px 30px rgb(0 0 0 / 0.45);
  }

  .bangs button {
    display: flex;
    gap: 12px;
    width: 100%;
    padding: 7px 10px;
    border: 0;
    border-radius: 8px;
    background: none;
    color: var(--text);
    font: inherit;
    font-size: 0.88rem;
    text-align: left;
    cursor: pointer;
  }

  .bangs button:hover,
  .bangs button.on {
    background: var(--surface-hover);
  }

  .key {
    min-width: 64px;
    color: var(--accent);
    font-family: ui-monospace, monospace;
  }

  .name {
    color: var(--text-muted);
  }
</style>
