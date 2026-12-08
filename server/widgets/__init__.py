"""Widget registry. To add a widget: write a module with a Widget subclass and list it here."""

from __future__ import annotations

from .base import Widget
from .bookmarks import BookmarksWidget
from .weather import WeatherWidget


def all_widgets() -> list[Widget]:
    return [WeatherWidget(), BookmarksWidget()]
