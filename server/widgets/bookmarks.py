"""Bookmarks from config.json. The simplest widget, and a template for new ones."""

from __future__ import annotations

from pydantic import BaseModel

from ..config import BookmarkGroup
from .base import Widget, WidgetContext


class BookmarksData(BaseModel):
    groups: list[BookmarkGroup]


class BookmarksWidget(Widget):
    id = "bookmarks"
    ttl = 60
    model = BookmarksData

    async def fetch(self, ctx: WidgetContext) -> BookmarksData:
        return BookmarksData(groups=ctx.config.bookmarks)
