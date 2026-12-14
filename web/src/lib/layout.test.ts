import { describe, expect, it } from 'vitest';
import { columnWidth, columnsFor, complete, freeze, move, place, resize, type Item, mergeBookmarks, renameCard } from './layout';

const GAP = 16;

describe('columnsFor', () => {
  it('fits your three window sizes', () => {
    // A 2560 px screen: half (1280), the narrower window (~2265) and full screen, minus 40 px padding each side.
    expect(columnsFor(1280 - 80, GAP)).toBe(2);
    expect(columnsFor(2285 - 14 - 80, GAP)).toBe(5); // a 2285 px window
    expect(columnsFor(2560 - 80, GAP)).toBe(5);
    expect(columnsFor(300, GAP)).toBe(1);
    expect(columnsFor(9000, GAP)).toBe(5);
    expect(columnWidth(2560 - 80, GAP)).toBe(420); // no stretching: the rest is room at the sides
    expect(columnWidth(300, GAP)).toBe(300);
  });
});

describe('complete', () => {
  it('keeps the saved order, drops gone cards and adds new ones at the end', () => {
    const saved: Item[] = [{ id: 'b', col: 1, span: 1 }, { id: 'gone', col: 0, span: 1 }, { id: 'a', col: 0, span: 2 }];
    const span = (id: string) => (id === 'c' ? 2 : 1);
    expect(complete(saved, ['a', 'b', 'c'], span)).toEqual([
      { id: 'b', col: 1, span: 1 },
      { id: 'a', col: 0, span: 2 },
      { id: 'c', col: null, span: 2 },
    ]);
    expect(complete(undefined, ['a'], span)).toEqual([{ id: 'a', col: null, span: 1 }]);
  });
});

describe('place', () => {
  it('stacks cards under each other with no gaps', () => {
    const items: Item[] = [
      { id: 'wide', col: 0, span: 2 },
      { id: 'tall', col: 2, span: 1 },
      { id: 'a', col: 0, span: 1 },
      { id: 'b', col: 1, span: 1 },
      { id: 'under-both', col: 0, span: 2 },
    ];
    const h = { wide: 100, tall: 300, a: 50, b: 80, 'under-both': 10 };
    const { placed, height } = place(items, h, 3, GAP);
    const y = Object.fromEntries(placed.map((p) => [p.id, p.y]));
    expect(y).toEqual({ wide: 0, tall: 0, a: 116, b: 116, 'under-both': 212 });
    expect(height).toBe(300);
  });

  it('puts auto cards in the shortest column, leftmost first', () => {
    const items: Item[] = [
      { id: 'a', span: 1 },
      { id: 'b', span: 1 },
      { id: 'c', span: 1 },
      { id: 'd', span: 1 },
      { id: 'e', span: 2 },
    ];
    const { placed } = place(items, { a: 100, b: 50, c: 200, d: 10, e: 10 }, 3, GAP);
    const col = Object.fromEntries(placed.map((p) => [p.id, p.col]));
    // d goes under b (the shortest); e needs two side-by-side columns and the lowest pair is a+d... b+d.
    expect(col).toEqual({ a: 0, b: 1, c: 2, d: 1, e: 0 });
  });

  it('fits spans and columns into fewer columns', () => {
    const { placed } = place([{ id: 'a', col: 4, span: 3 }], { a: 10 }, 2, GAP);
    expect(placed[0]).toMatchObject({ col: 0, span: 2 });
  });
});

describe('move, freeze and resize', () => {
  const items: Item[] = [
    { id: 'a', col: 0, span: 1 },
    { id: 'b', col: 0, span: 1 },
    { id: 'c', col: 1, span: 1 },
  ];
  const h = { a: 100, b: 100, c: 100 };

  it('drops a card above the first card whose middle is below it', () => {
    const { placed } = place(items, h, 2, GAP);
    expect(move(items, placed, 'c', 0, 10).map((i) => i.id)).toEqual(['c', 'a', 'b']);
    expect(move(items, placed, 'c', 0, 80).map((i) => i.id)).toEqual(['a', 'c', 'b']);
    expect(move(items, placed, 'a', 1, 500)).toEqual([items[1], items[2], { id: 'a', col: 1, span: 1 }]);
  });

  it('freezes auto columns where they are', () => {
    const auto: Item[] = [{ id: 'a', span: 1 }, { id: 'b', span: 1 }];
    const { placed } = place(auto, h, 2, GAP);
    expect(freeze(auto, placed)).toEqual([{ id: 'a', col: 0, span: 1 }, { id: 'b', col: 1, span: 1 }]);
  });

  it('resizes within the grid', () => {
    expect(resize(items, 'c', 3, 2)).toContainEqual({ id: 'c', col: 0, span: 2 });
    expect(resize(items, 'a', 0, 3)).toContainEqual({ id: 'a', col: 0, span: 1 });
  });
});

describe('mergeBookmarks', () => {
  it('turns group cards into one bookmarks card at the first one', () => {
    const saved = [
      { id: 'twitch', col: 0, span: 1 },
      { id: 'bookmarks:Games', col: 2, span: 1 },
      { id: 'anki', col: 4, span: 1 },
      { id: 'bookmarks:Watch', col: 1, span: 1 },
    ];
    expect(mergeBookmarks(saved, 3)).toEqual([
      { id: 'twitch', col: 0, span: 1 },
      { id: 'bookmarks', col: 1, span: 3 },
      { id: 'anki', col: 4, span: 1 },
    ]);
  });

  it('leaves other layouts alone', () => {
    const saved = [{ id: 'bookmarks', col: 0, span: 2 }];
    expect(mergeBookmarks(saved, 3)).toBe(saved);
    expect(mergeBookmarks(undefined, 3)).toBeUndefined();
  });
});

describe('renameCard', () => {
  it('keeps the spot under the new name', () => {
    const saved = [{ id: 'twitch', col: 0, span: 1 }, { id: 'news', col: 1, span: 2 }];
    expect(renameCard(saved, 'twitch', 'live')).toEqual([{ id: 'live', col: 0, span: 1 }, { id: 'news', col: 1, span: 2 }]);
    expect(renameCard(saved, 'nope', 'live')).toBe(saved);
  });
});
