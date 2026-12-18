<script lang="ts">
  // The card grid: as many fixed-width columns as fit (up to 5), centred, cards placed by lib/layout. In edit mode cards can be dragged to a new
  // spot and made wider or narrower by dragging their right edge; `onchange` gets the new layout when you let go.
  import type { Snippet } from 'svelte';
  import { columnWidth, columnsFor, freeze, move, place, resize, type Item, type Placed } from '../lib/layout';

  let {
    items,
    editing = false,
    waiting = false,
    gap = 16,
    cols = $bindable(1),
    inner = $bindable(0),
    card,
    onchange,
  }: {
    items: Item[];
    editing?: boolean;
    waiting?: boolean; // no data yet (saved or fresh): stay hidden, so cards don't change size once shown
    gap?: number;
    cols?: number;
    inner?: number; // the grid's own width, so the page can line up with it
    card: Snippet<[string]>;
    onchange: (items: Item[]) => void;
  } = $props();

  let width = $state(0); // the room there is; the grid itself is `inner` wide, centred in it
  let heights = $state<Record<string, number>>({});
  let ready = $state(false); // first placement done: the grid is shown

  const colWidth = $derived(columnWidth(width, gap));
  const step = $derived(colWidth + gap); // one column plus one gap
  $effect(() => {
    cols = columnsFor(width, gap);
    inner = Math.max(0, cols * step - gap);
  });

  // While dragging or resizing, `work` is the layout being shaped; otherwise the saved one is shown.
  type Drag = { id: string; kind: 'move' | 'resize'; grabX: number; grabY: number; x: number; y: number };
  let drag = $state<Drag | null>(null);
  let work = $state<Item[] | null>(null);
  const shown = $derived(work ?? items);
  const layout = $derived(place(shown, heights, cols, gap));
  const at = $derived(new Map(layout.placed.map((p) => [p.id, p])));

  let box: HTMLDivElement;

  $effect(() => {
    if (ready || waiting || !items.length) return;
    if (items.every((i) => heights[i.id] !== undefined)) {
      requestAnimationFrame(() => (ready = true));
    }
  });
  // Don't wait forever on a card that never reports a size (counted from when there's data to show).
  $effect(() => {
    if (waiting) return;
    const t = setTimeout(() => (ready = true), 400);
    return () => clearTimeout(t);
  });

  function measure(node: HTMLElement, id: string) {
    const ro = new ResizeObserver(() => {
      const h = node.offsetHeight;
      if (heights[id] !== h) heights[id] = h;
    });
    ro.observe(node);
    return {
      destroy() {
        ro.disconnect();
        delete heights[id];
      },
    };
  }

  function point(e: PointerEvent): { x: number; y: number } {
    const r = box.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }

  function start(e: PointerEvent, id: string, kind: Drag['kind']) {
    if (e.button !== 0) return;
    e.preventDefault();
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    const p = at.get(id);
    if (!p) return;
    const { x, y } = point(e);
    work = freeze(items, layout.placed);
    drag = { id, kind, grabX: x - p.col * step, grabY: y - p.y, x, y };
  }

  function onmove(e: PointerEvent) {
    if (!drag || !work) return;
    const { x, y } = point(e);
    drag.x = x;
    drag.y = y;
    const me = work.find((i) => i.id === drag!.id);
    if (!me) return;
    let next: Item[];
    if (drag.kind === 'move') {
      const col = Math.max(0, Math.min(cols - me.span, Math.round((x - drag.grabX) / step)));
      // Compare against the other cards only, so the drop spot doesn't flicker as they shift around.
      const rest = work.filter((i) => i.id !== drag!.id);
      next = move(work, place(rest, heights, cols, gap).placed, drag.id, col, y - drag.grabY);
    } else {
      const left = (me.col ?? 0) * step;
      next = resize(work, drag.id, Math.round((x - left + gap) / step), cols);
    }
    if (JSON.stringify(next) !== JSON.stringify(work)) work = next;
  }

  function end() {
    if (!drag || !work) return;
    const changed = JSON.stringify(work) !== JSON.stringify(freeze(items, place(items, heights, cols, gap).placed));
    const result = work;
    drag = null;
    work = null;
    if (changed) onchange(result);
  }

  function cellStyle(p: Placed | undefined): string {
    if (!p) return 'display: none';
    const w = p.span * colWidth + (p.span - 1) * gap;
    if (drag?.id === p.id && drag.kind === 'move') {
      return `width: ${w}px; transform: translate(${drag.x - drag.grabX}px, ${drag.y - drag.grabY}px)`;
    }
    return `width: ${w}px; transform: translate(${p.col * step}px, ${p.y}px)`;
  }

  const dragged = $derived(drag ? at.get(drag.id) : undefined);
</script>

<div class="room" bind:clientWidth={width}>
<div
  class="grid"
  class:ready
  class:editing
  bind:this={box}
  style="width: {cols * step - gap}px; height: {layout.height}px"
>
  {#if dragged && drag?.kind === 'move'}
    <!-- Where the card will land. -->
    <div
      class="slot"
      style="width: {dragged.span * colWidth + (dragged.span - 1) * gap}px; height: {dragged.h}px;
        transform: translate({dragged.col * step}px, {dragged.y}px)"
    ></div>
  {/if}
  {#each shown as item (item.id)}
    <div class="cell" class:dragging={drag?.id === item.id} style={cellStyle(at.get(item.id))} use:measure={item.id}>
      {@render card(item.id)}
      {#if editing}
        <div
          class="cover"
          role="button"
          tabindex="-1"
          aria-label="Move card"
          onpointerdown={(e) => start(e, item.id, 'move')}
          onpointermove={onmove}
          onpointerup={end}
          onpointercancel={end}
        ></div>
        <div
          class="edge"
          role="slider"
          tabindex="-1"
          aria-label="Card width"
          aria-valuenow={item.span}
          onpointerdown={(e) => start(e, item.id, 'resize')}
          onpointermove={onmove}
          onpointerup={end}
          onpointercancel={end}
        ></div>
      {/if}
    </div>
  {/each}
</div>
</div>

<style>
  .grid {
    position: relative;
    margin: 0 auto;
    visibility: hidden;
  }

  .grid.ready {
    visibility: visible;
  }

  .cell {
    position: absolute;
    top: 0;
    left: 0;
    display: flex;
    flex-direction: column;
    gap: var(--gap);
  }

  /* Cards glide only while you arrange them. Otherwise a card that changes height (fresh data, an image
     loading) moves the ones below it at once, instead of sliding them across the page. */
  .ready.editing .cell {
    transition:
      transform 0.18s ease,
      width 0.18s ease;
  }

  .ready.editing .cell.dragging {
    z-index: 10;
    transition: width 0.18s ease;
  }

  .cell.dragging :global(.card) {
    box-shadow: 0 12px 40px rgb(0 0 0 / 0.5);
  }

  .editing .cell :global(.card) {
    outline: 1px dashed color-mix(in srgb, var(--accent) 45%, transparent);
    outline-offset: -1px;
  }

  .cover {
    position: absolute;
    inset: 0;
    border-radius: var(--radius);
    cursor: grab;
    touch-action: none;
  }

  .dragging .cover {
    cursor: grabbing;
  }

  .cover:hover {
    background: color-mix(in srgb, var(--accent) 6%, transparent);
  }

  .edge {
    position: absolute;
    top: 12px;
    bottom: 12px;
    right: -6px;
    width: 12px;
    cursor: ew-resize;
    touch-action: none;
  }

  .edge::after {
    content: '';
    position: absolute;
    top: 50%;
    left: 4px;
    width: 4px;
    height: 36px;
    margin-top: -18px;
    border-radius: 2px;
    background: var(--accent);
    opacity: 0.5;
  }

  .edge:hover::after {
    opacity: 1;
  }

  .slot {
    position: absolute;
    top: 0;
    left: 0;
    border: 2px dashed color-mix(in srgb, var(--accent) 50%, transparent);
    border-radius: var(--radius);
    transition: transform 0.18s ease;
  }

  @media (prefers-reduced-motion: reduce) {
    .ready.editing .cell,
    .slot {
      transition: none;
    }
  }
</style>
