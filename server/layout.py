"""Where each card sits on the page, saved per column count.

The page picks a column count from the window width (3 at half screen, 5 or 6 when wider), and each count has
its own arrangement, so every window size you use keeps the layout you gave it. Kept in SQLite, not config.json:
it changes by dragging, and saving it shouldn't reload every widget.
"""

from __future__ import annotations

import json
import sqlite3
import time
from typing import Optional

from pydantic import BaseModel, Field

KEY = "page-layout"
MAX_COLUMNS = 8


class LayoutItem(BaseModel):
    # A widget id, or "bookmarks:<group name>" for one bookmark group.
    id: str = Field(min_length=1, max_length=200)
    col: Optional[int] = Field(default=None, ge=0, lt=MAX_COLUMNS)  # None: the shortest column
    span: int = Field(default=1, ge=1, le=3)  # columns wide


class LayoutUpdate(BaseModel):
    items: list[LayoutItem] = Field(max_length=200)  # top to bottom, as placed


# Column count (as text, for JSON) → items in placing order.
Layouts = dict[str, list[LayoutItem]]


def load(db: sqlite3.Connection) -> Layouts:
    row = db.execute("SELECT value FROM cache WHERE key = ?", (KEY,)).fetchone()
    if not row:
        return {}
    raw = json.loads(row[0])
    return {cols: [LayoutItem(**i) for i in items] for cols, items in raw.items()}


def _save(db: sqlite3.Connection, layouts: Layouts) -> None:
    value = json.dumps({c: [i.model_dump() for i in items] for c, items in layouts.items()})
    db.execute(
        "INSERT INTO cache (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (KEY, value, time.time()),
    )
    db.commit()


def put(db: sqlite3.Connection, cols: int, items: list[LayoutItem]) -> Layouts:
    layouts = load(db)
    seen: set[str] = set()
    clean = []
    for i in items:  # first one wins if an id is repeated; spans and columns fit the count
        if i.id in seen:
            continue
        seen.add(i.id)
        span = min(i.span, cols)
        col = None if i.col is None else min(i.col, cols - span)
        clean.append(LayoutItem(id=i.id, col=col, span=span))
    # Cards the page didn't mention keep their place at the end: in privacy mode it doesn't see every bookmark
    # group, and moving the ones it does see mustn't forget the others.
    clean += [i for i in layouts.get(str(cols), []) if i.id not in seen]
    layouts[str(cols)] = clean
    _save(db, layouts)
    return layouts


def visible(layouts: Layouts, bookmark_groups: Optional[set[str]]) -> Layouts:
    """Layouts without bookmark groups the page isn't shown (their names stay private while streaming).

    `bookmark_groups` None means no filtering.
    """
    if bookmark_groups is None:
        return layouts
    keep = lambda i: not i.id.startswith("bookmarks:") or i.id.removeprefix("bookmarks:") in bookmark_groups
    return {c: [i for i in items if keep(i)] for c, items in layouts.items()}


def reset(db: sqlite3.Connection, cols: int) -> Layouts:
    layouts = load(db)
    layouts.pop(str(cols), None)
    _save(db, layouts)
    return layouts
