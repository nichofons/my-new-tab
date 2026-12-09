<script lang="ts">
  // Neutral stand-in for a widget withheld in privacy mode. Deliberately says nothing about the content.
  import Card from './Card.svelte';

  let { title }: { title: string } = $props();
</script>

<Card {title}>
  <p class="hidden">Hidden while streaming</p>
</Card>

<style>
  .hidden {
    margin: 0;
    padding: 18px 0;
    text-align: center;
    color: var(--text-muted);
    font-size: 0.85rem;
    opacity: 0.7;
  }
</style>
