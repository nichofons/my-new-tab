"""Tasks widget: open tasks plus the ones ticked off today, straight from SQLite."""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from ..tasks import Task, TaskStore
from .base import Widget, WidgetContext


class TasksData(BaseModel):
    tasks: list[Task]
    #: "Today" in your time zone, so the page groups overdue / today / upcoming the same way.
    today: dt.date


def local_now(ctx: WidgetContext) -> dt.datetime:
    return dt.datetime.now(ZoneInfo(ctx.config.timezone))


class TasksWidget(Widget):
    id = "tasks"
    ttl = 0  # local data: always read fresh
    model = TasksData
    privacy = "hide"

    async def fetch(self, ctx: WidgetContext) -> TasksData:
        now = local_now(ctx)
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        return TasksData(tasks=TaskStore(ctx.db).list(done_since=start_of_day), today=now.date())
