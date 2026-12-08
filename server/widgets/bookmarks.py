"""Bookmarks from config.json. The simplest widget, and a template for new ones."""

from __future__ import annotations

from pydantic import BaseModel

from ..favicons import domain_of
from .base import Widget, WidgetContext


class Tile(BaseModel):
    name: str
    url: str
    domain: str  # used for the icon: GET /api/favicon/<domain>


class Group(BaseModel):
    name: str
    tiles: list[Tile]


class BookmarksData(BaseModel):
    groups: list[Group]


class BookmarksWidget(Widget):
    id = "bookmarks"
    ttl = 60
    model = BookmarksData

    async def fetch(self, ctx: WidgetContext) -> BookmarksData:
        return BookmarksData(groups=[
            Group(name=g.group, tiles=[Tile(name=b.name, url=b.url, domain=domain_of(b.url)) for b in g.items])
            for g in ctx.config.bookmarks
        ])
