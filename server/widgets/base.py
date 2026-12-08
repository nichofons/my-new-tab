"""The widget contract (see PLAN.md §5)."""

from __future__ import annotations

from dataclasses import dataclass

import httpx
from pydantic import BaseModel

from ..config import Config


@dataclass
class WidgetContext:
    """Shared things every widget can use."""

    config: Config
    http: httpx.AsyncClient


class Widget:
    #: Unique id; also the key in /api/bootstrap and the URL /api/widgets/<id>.
    id: str = ""
    #: Seconds before cached data counts as stale and is refetched.
    ttl: float = 300
    #: The pydantic model fetch() returns. It becomes the widget's TypeScript type on the frontend.
    model: type[BaseModel] = BaseModel

    async def fetch(self, ctx: WidgetContext) -> BaseModel:
        """Return fresh data. Raise on failure: the cache keeps the last good result."""
        raise NotImplementedError
