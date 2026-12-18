"""Widget registry. To add a widget: write a module with a Widget subclass and list it here."""

from __future__ import annotations

from .anki import AnkiWidget
from .base import Widget
from .bookmarks import BookmarksWidget
from .calendar import CalendarWidget
from .news import NewsWidget
from .tasks import TasksWidget
from .twitch import TwitchWidget
from .weather import WeatherWidget
from .youtube import YouTubeWidget


def all_widgets() -> list[Widget]:
    return [WeatherWidget(), TasksWidget(), BookmarksWidget(), NewsWidget(), TwitchWidget(), YouTubeWidget(), AnkiWidget(),
            CalendarWidget()]
