"""Widget cache: serve the last good result right away, refresh it in the background when stale.

Results are kept in SQLite, so a restarted server still answers instantly with the last known data.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import time
from typing import Any

from .widgets.base import Widget, WidgetContext

log = logging.getLogger(__name__)


class WidgetCache:
    def __init__(self, conn: sqlite3.Connection, ctx: WidgetContext):
        self.conn = conn
        self.ctx = ctx
        self._locks: dict[str, asyncio.Lock] = {}
        self._errors: dict[str, str] = {}

    def _read(self, key: str) -> tuple[Any, float] | None:
        row = self.conn.execute(
            "SELECT value, updated_at FROM cache WHERE key = ?", (key,)
        ).fetchone()
        return (json.loads(row[0]), row[1]) if row else None

    def _write(self, key: str, value: Any) -> float:
        now = time.time()
        self.conn.execute(
            "INSERT INTO cache (key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (key, json.dumps(value), now),
        )
        self.conn.commit()
        return now

    async def refresh(self, widget: Widget, *, again: bool = False) -> None:
        """Fetch fresh data for one widget. Only one fetch per widget runs at a time.

        If one is already running, wait for it. With `again` (after a settings change), fetch once more after it:
        the running fetch started with the old settings, and its result mustn't stand.
        """
        lock = self._locks.setdefault(widget.id, asyncio.Lock())
        if lock.locked() and not again:
            async with lock:  # someone else is already fetching; just wait for them
                return
        async with lock:
            try:
                data = await widget.fetch(self.ctx)
                self._write(widget.id, data.model_dump(mode="json"))
                self._errors.pop(widget.id, None)
            except Exception as exc:  # one failing widget must never break the others
                log.warning("widget %s failed: %s", widget.id, exc)
                self._errors[widget.id] = str(exc) or type(exc).__name__

    async def get(self, widget: Widget, *, force: bool = False, wait: bool = False) -> dict:
        """Return the widget's entry for the API.

        Fresh data is returned as-is. Stale data is returned at once and refreshed in the
        background, unless `wait` is set or there is nothing cached yet.
        """
        cached = self._read(widget.id)
        stale = force or cached is None or time.time() - cached[1] > widget.ttl
        if stale:
            if wait or cached is None or widget.ttl == 0:
                await self.refresh(widget)
                cached = self._read(widget.id)
            else:
                asyncio.create_task(self.refresh(widget))
        return {
            "data": widget.annotate(cached[0], self.ctx) if cached else None,
            "updatedAt": cached[1] if cached else None,
            "error": self._errors.get(widget.id),
        }
