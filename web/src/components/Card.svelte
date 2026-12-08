<script lang="ts">
  // Common frame for widgets: title, body, and a quiet note when the data source is failing.
  import type { Snippet } from 'svelte';
  import { ago } from '../lib/time';

  let {
    title,
    updatedAt = null,
    error = null,
    wide = false,
    children,
  }: {
    title: string;
    updatedAt?: number | null;
    error?: string | null;
    wide?: boolean;
    children: Snippet;
  } = $props();
</script>

<section class="card" class:wide>
  <h2>{title}</h2>
  {@render children()}
  {#if error}
    <p class="stale" title={error}>Couldn't refresh · showing data from {ago(updatedAt)}</p>
  {/if}
</section>

<style>
  .wide {
    grid-column: span 2;
  }

  @media (max-width: 760px) {
    .wide {
      grid-column: auto;
    }
  }

  .stale {
    margin: 12px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
