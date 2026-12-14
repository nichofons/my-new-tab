// Card layout: how many columns fit, and where each card goes.
//
// Cards are placed top to bottom in list order. Each one goes in its saved column (or, with no saved column,
// wherever the columns are shortest) and sits right under whatever is already in the columns it covers. So there
// are no gaps under short cards, and a layout is just an ordered list of { id, col, span }.

export type Item = { id: string; col?: number | null; span: number };
export type Placed = { id: string; col: number; span: number; y: number; h: number };

export const COLUMN = 420; // px; columns keep this width, and room left over goes to the sides
export const MAX_COLUMNS = 5;
export const MAX_SPAN = 3;

/** How many columns fit in `width` px with `gap` px between them: 2 at half of a 2560 px screen, 5 from ~2250 px. */
export function columnsFor(width: number, gap: number): number {
  return Math.max(1, Math.min(MAX_COLUMNS, Math.floor((width + gap) / (COLUMN + gap))));
}

/** The width of one column: always COLUMN, unless even one column doesn't fit. */
export function columnWidth(width: number, gap: number): number {
  return Math.max(0, Math.min(COLUMN, (width + gap) / columnsFor(width, gap) - gap));
}

/** The saved layout for `ids`, completed: cards it doesn't mention go at the end (in `ids` order), in auto columns. */
/**
 * Layouts saved while each bookmark group was its own card ("bookmarks:<group>") get one "bookmarks" card instead,
 * where the first group card was, starting at the leftmost group's column.
 */
export function mergeBookmarks(saved: Item[] | undefined, span: number): Item[] | undefined {
  if (!saved?.some((i) => i.id.startsWith('bookmarks:')) || saved.some((i) => i.id === 'bookmarks')) return saved;
  const groups = saved.filter((i) => i.id.startsWith('bookmarks:'));
  const cols = groups.map((i) => i.col).filter((c): c is number => c !== null);
  const merged: Item = { id: 'bookmarks', col: cols.length ? Math.min(...cols) : null, span };
  const first = saved.indexOf(groups[0]);
  return saved.flatMap((i, n) => (n === first ? [merged] : i.id.startsWith('bookmarks:') ? [] : [i]));
}

/** Layouts saved before a card was renamed keep its spot under the new name. */
export function renameCard(saved: Item[] | undefined, from: string, to: string): Item[] | undefined {
  if (!saved?.some((i) => i.id === from) || saved.some((i) => i.id === to)) return saved;
  return saved.map((i) => (i.id === from ? { ...i, id: to } : i));
}

export function complete(saved: Item[] | undefined, ids: string[], defaultSpan: (id: string) => number): Item[] {
  const wanted = new Set(ids);
  const out = (saved ?? []).filter((i) => wanted.has(i.id));
  const have = new Set(out.map((i) => i.id));
  for (const id of ids) if (!have.has(id)) out.push({ id, col: null, span: defaultSpan(id) });
  return out;
}

/** Positions for every item, given each card's height. Unmeasured cards count as 0 px tall. */
export function place(items: Item[], heights: Record<string, number>, cols: number, gap: number): { placed: Placed[]; height: number } {
  const bottoms = new Array<number>(cols).fill(0);
  const top = (col: number, span: number) => Math.max(...bottoms.slice(col, col + span));
  const placed: Placed[] = [];
  for (const item of items) {
    const span = Math.max(1, Math.min(item.span, cols));
    let col = item.col ?? -1;
    if (col < 0) {
      // Shortest spot; leftmost wins a tie.
      col = 0;
      for (let c = 1; c <= cols - span; c++) if (top(c, span) < top(col, span)) col = c;
    } else {
      col = Math.min(col, cols - span);
    }
    const y = top(col, span);
    const h = heights[item.id] ?? 0;
    for (let c = col; c < col + span; c++) bottoms[c] = y + h + gap;
    placed.push({ id: item.id, col, span, y, h });
  }
  return { placed, height: Math.max(0, Math.max(...bottoms) - gap) };
}

/** Every item with the column it's in right now, so auto cards stay put while others are dragged around. */
export function freeze(items: Item[], placed: Placed[]): Item[] {
  const at = new Map(placed.map((p) => [p.id, p]));
  return items.map((i) => ({ ...i, col: at.get(i.id)?.col ?? i.col ?? 0, span: at.get(i.id)?.span ?? i.span }));
}

const overlaps = (a: { col: number; span: number }, b: { col: number; span: number }) =>
  a.col < b.col + b.span && b.col < a.col + a.span;

/**
 * Move `id` to column `col`, with its top edge at `y` px: it goes in front of the first card in those columns whose
 * middle is below `y`, or after all of them.
 */
export function move(items: Item[], placed: Placed[], id: string, col: number, y: number): Item[] {
  const me = items.find((i) => i.id === id);
  if (!me) return items;
  const target = { col, span: me.span };
  const rest = items.filter((i) => i.id !== id);
  const at = new Map(placed.map((p) => [p.id, p]));
  const before = rest.findIndex((i) => {
    const p = at.get(i.id);
    return p !== undefined && overlaps(p, target) && p.y + p.h / 2 > y;
  });
  const moved = { ...me, col };
  if (before < 0) return [...rest, moved];
  return [...rest.slice(0, before), moved, ...rest.slice(before)];
}

/** Make `id` `span` columns wide, keeping it inside the grid. */
export function resize(items: Item[], id: string, span: number, cols: number): Item[] {
  return items.map((i) => {
    if (i.id !== id) return i;
    const s = Math.max(1, Math.min(span, MAX_SPAN, cols));
    return { ...i, span: s, col: i.col == null ? i.col : Math.min(i.col, cols - s) };
  });
}
