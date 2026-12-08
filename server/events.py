"""In-process event bus behind /api/events: privacy changes, task changes, and anything later."""

from __future__ import annotations

import asyncio
from typing import Any

Event = tuple[str, Any]  # (event name, pydantic model or JSON-able dict)


class EventBus:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[Event]] = set()

    def subscribe(self) -> asyncio.Queue[Event]:
        q: asyncio.Queue[Event] = asyncio.Queue()
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[Event]) -> None:
        self._subscribers.discard(q)

    def publish(self, event: str, payload: Any) -> None:
        for q in list(self._subscribers):
            q.put_nowait((event, payload))
