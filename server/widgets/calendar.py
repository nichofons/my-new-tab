"""This week's events from your calendars, read from their secret iCal addresses (PLAN.md §4: read-only ICS).

Google Calendar: Settings → (a calendar) → Integrate calendar → "Secret address in iCal format". Paste it under
Settings → Calendar → Your calendars, one at a time (stored comma-separated in .env). Repeating events are
expanded, times are shown in config.json's time zone, and an event spanning several days shows on each of them.

US public holidays come from Google's public holiday calendar (config.json → calendar.holidays, on by default). They
are public, so they stay on the strip while you stream.

While you stream, calendars named in config.json → calendar.safeOnStream (and the holidays) are sent as they are.
Those in calendar.busyOnStream are sent as "Busy" blocks: the times, not the titles or places. The others' events and
names stay on the server.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os
from typing import Optional
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events
from pydantic import BaseModel

from .base import Widget, WidgetContext

log = logging.getLogger(__name__)

SECRET = "CALENDAR_ICS_URLS"
HOLIDAYS_URL = "https://calendar.google.com/calendar/ical/en.usa%23holiday%40group.v.calendar.google.com/public/basic.ics"
HOLIDAYS_NAME = "US holidays"  # used if the feed can't be read
FEED_TIMEOUT = 20  # seconds; a Google calendar with years of history can be a few MB
MAX_TITLE = 200


class CalendarEvent(BaseModel):
    title: str
    start: dt.datetime  # in your time zone; midnight for all-day events
    end: dt.datetime  # exclusive
    allDay: bool = False
    location: str = ""
    calendar: int = 0  # index into CalendarData.calendars, for its colour


class CalendarDay(BaseModel):
    date: dt.date
    events: list[CalendarEvent]  # all-day ones first, then by start time


class CalendarData(BaseModel):
    days: list[CalendarDay]  # the week, in order
    today: dt.date
    calendars: list[str]  # calendar names, in the order their addresses were given ("" if hidden while streaming)
    safe: list[bool] = []  # per calendar: still shown while you stream
    busy: list[bool] = []  # per calendar: shown as "Busy" while you stream (times only)
    hiddenCalendars: int = 0  # how many calendars privacy mode is hiding right now
    setupNeeded: bool = False  # no secret iCal address yet
    holidays: str = ""  # the name of the built-in holidays calendar, if it's on
    failed: list[str] = []  # calendars that couldn't be read this time


def calendar_urls() -> list[str]:
    """Your calendars' addresses, in order. Stored comma-separated; Settings adds and removes them one at a time."""
    raw = os.environ.get(SECRET, "").replace(";", ",")
    return [u.strip() for u in raw.split(",") if is_calendar_url(u.strip())]


def is_calendar_url(url: str) -> bool:
    return url.startswith(("https://", "http://", "webcal://")) and "," not in url and ";" not in url


AROUND = 3  # days shown before and after today


def days_around(today: dt.date) -> list[dt.date]:
    """The strip's 7 days: the 3 before today, today, and the 3 after."""
    return [today + dt.timedelta(days=i) for i in range(-AROUND, AROUND + 1)]


def _as_local(value: dt.date | dt.datetime, zone: ZoneInfo) -> tuple[dt.datetime, bool]:
    """(datetime in `zone`, is all-day). Floating times (no zone) are taken as already local."""
    if isinstance(value, dt.datetime):
        return (value.replace(tzinfo=zone) if value.tzinfo is None else value.astimezone(zone)), False
    return dt.datetime.combine(value, dt.time(), zone), True


def parse_events(raw: bytes, days: list[dt.date], zone: ZoneInfo, index: int) -> tuple[str, list[CalendarEvent]]:
    """(calendar name, its events that touch `days`)."""
    cal = icalendar.Calendar.from_ical(raw)
    name = str(cal.get("X-WR-CALNAME") or f"Calendar {index + 1}")
    first = dt.datetime.combine(days[0], dt.time(), zone)
    after = dt.datetime.combine(days[-1] + dt.timedelta(days=1), dt.time(), zone)
    out = []
    for ev in recurring_ical_events.of(cal).between(first, after):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        start_raw = ev.decoded("DTSTART")
        start, all_day = _as_local(start_raw, zone)
        if ev.get("DTEND") is not None:
            end, _ = _as_local(ev.decoded("DTEND"), zone)
        elif ev.get("DURATION") is not None:
            end = start + ev.decoded("DURATION")
        else:
            end = start + (dt.timedelta(days=1) if all_day else dt.timedelta(0))
        title = " ".join(str(ev.get("SUMMARY") or "(No title)").split())[:MAX_TITLE]
        location = " ".join(str(ev.get("LOCATION") or "").split())[:MAX_TITLE]
        out.append(CalendarEvent(title=title, start=start, end=max(end, start), allDay=all_day,
                                 location=location, calendar=index))
    return name, out


def by_day(events: list[CalendarEvent], days: list[dt.date], zone: ZoneInfo) -> list[CalendarDay]:
    """Each day with the events that overlap it (a zero-length event counts on the day it starts)."""
    out = []
    for d in days:
        start = dt.datetime.combine(d, dt.time(), zone)
        end = start + dt.timedelta(days=1)
        todays = [e for e in events if e.start < end and (e.end > start or e.start == e.end >= start)]
        todays.sort(key=lambda e: (not e.allDay, e.start, e.end, e.title.lower()))
        out.append(CalendarDay(date=d, events=todays))
    return out


class CalendarWidget(Widget):
    id = "calendar"
    ttl = 600  # 10 minutes
    model = CalendarData
    privacy = "redact"  # only calendars marked safe on stream are sent while you're live

    def redact(self, data: CalendarData) -> CalendarData:
        n = len(data.calendars)
        safe = data.safe + [False] * (n - len(data.safe))
        busy = [b and not s for b, s in zip(data.busy + [False] * (n - len(data.busy)), safe)]

        def visible(e: CalendarEvent) -> list[CalendarEvent]:
            if safe[e.calendar]:
                return [e]
            if busy[e.calendar]:
                return [e.model_copy(update={"title": "Busy", "location": ""})]
            return []

        days = [d.model_copy(update={"events": [v for e in d.events for v in visible(e)]}) for d in data.days]
        return data.model_copy(update={
            "days": days,
            "calendars": [name if s else "" for name, s in zip(data.calendars, safe)],
            "failed": [],
            "hiddenCalendars": sum(1 for s, b in zip(safe, busy) if not s and not b),
        })

    async def _read(self, ctx: WidgetContext, url: str) -> bytes:
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://"):]
        r = await ctx.http.get(url, timeout=FEED_TIMEOUT, follow_redirects=True)
        r.raise_for_status()
        return r.content

    async def fetch(self, ctx: WidgetContext) -> CalendarData:
        zone = ZoneInfo(ctx.config.timezone)
        today = dt.datetime.now(zone).date()
        days = days_around(today)
        mine = calendar_urls()
        holidays = ctx.config.calendar.holidays
        urls = mine + ([HOLIDAYS_URL] if holidays else [])  # holidays last, so your calendars keep their colours
        if not urls:
            return CalendarData(days=by_day([], days, zone), today=today, calendars=[], setupNeeded=True)

        raws = await asyncio.gather(*(self._read(ctx, u) for u in urls), return_exceptions=True)
        names: list[str] = []
        events: list[CalendarEvent] = []
        failed: list[str] = []
        for i, raw in enumerate(raws):
            try:
                if isinstance(raw, BaseException):
                    raise raw
                name, found = parse_events(raw, days, zone, i)
            except Exception as exc:
                log.warning("calendar %d failed: %r", i + 1, exc)
                fallback = HOLIDAYS_NAME if i == len(mine) else f"Calendar {i + 1}"
                names.append(fallback)
                failed.append(fallback)
                continue
            names.append(name)
            events += found
        if len(failed) == len(urls):
            raise RuntimeError("Couldn't read your calendar")  # keeps the last good result
        shown = set(ctx.config.calendar.safeOnStream)
        busy = set(ctx.config.calendar.busyOnStream)
        holiday_name = names[len(mine)] if holidays else ""
        return CalendarData(days=by_day(events, days, zone), today=today, calendars=names, failed=failed,
                            safe=[n in shown or i == len(mine) for i, n in enumerate(names)],
                            busy=[n in busy for n in names], setupNeeded=not mine, holidays=holiday_name)
