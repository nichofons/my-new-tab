"""The widget contract (see PLAN.md §5)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

import httpx
from pydantic import BaseModel

from ..config import Config, PrivacyLevel


@dataclass
class WidgetContext:
    """Shared things every widget can use."""

    config: Config
    http: httpx.AsyncClient
    db: sqlite3.Connection


class Widget:
    #: Unique id; also the key in /api/bootstrap and the URL /api/widgets/<id>.
    id: str = ""
    #: Seconds before cached data counts as stale and is refetched. 0 = always read fresh
    #: (for local data like tasks, which is cheap to read and must never be out of date).
    ttl: float = 300
    #: The pydantic model fetch() returns. It becomes the widget's TypeScript type on the frontend.
    model: type[BaseModel] = BaseModel
    #: What happens to this widget in streaming privacy mode (PLAN.md §2.2):
    #:   "public": shown as normal; "redact": shown through redact(); "hide": not sent at all.
    #: Can be overridden per widget in config.json → privacy.widgets.
    privacy: PrivacyLevel = "hide"

    async def fetch(self, ctx: WidgetContext) -> BaseModel:
        """Return fresh data. Raise on failure: the cache keeps the last good result."""
        raise NotImplementedError

    def annotate(self, data: dict, ctx: WidgetContext) -> dict:
        """Add details that change more often than the data is fetched (e.g. news read state).

        Called on every read, cached or not, with the JSON form of the data. Default: no change.
        """
        return data

    def redact(self, data: BaseModel) -> BaseModel:
        """Return a copy of `data` with personal details removed. Used when the level is "redact".

        The default removes everything, so a widget that forgets to implement this fails safe.
        """
        return None  # type: ignore[return-value]
