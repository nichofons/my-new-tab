<script lang="ts">
  // An editable list of short strings (channel names). Enter in the last box adds a new one.
  let { items = $bindable(), placeholder = '' }: { items: string[]; placeholder?: string } = $props();

  let next = $state('');

  function add(): void {
    const parts = next.split(/[\s,]+/).filter(Boolean); // pasting "a, b c" adds three
    for (const p of parts) if (!items.includes(p)) items.push(p);
    next = '';
  }
</script>

{#each items as _, i (i)}
  <div class="rowline">
    <input type="text" bind:value={items[i]} aria-label="Channel {i + 1}" />
    <button class="icon danger" title="Remove" onclick={() => items.splice(i, 1)}>✕</button>
  </div>
{/each}
<div class="rowline">
  <input
    type="text"
    bind:value={next}
    {placeholder}
    onkeydown={(e) => e.key === 'Enter' && (e.preventDefault(), add())}
    onblur={add}
  />
  <span class="icon"></span>
</div>
