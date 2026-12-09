<script lang="ts">
  // Common frame for widgets: title (optional), body, and a quiet note when the data source is failing.
  import type { Snippet } from 'svelte';
  import { ago } from '../lib/time';

  let {
    title,
    updatedAt = null,
    error = null,
    children,
  }: {
    title?: string;
    updatedAt?: number | null;
    error?: string | null;
    children: Snippet;
  } = $props();
</script>

<section class="card">
  {#if title}<h2>{title}</h2>{/if}
  {@render children()}
  {#if error}
    <p class="stale" title={error}>Couldn't refresh · showing data from {ago(updatedAt)}</p>
  {/if}
</section>

<style>
  .stale {
    margin: 12px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
