"""Quick-add parsing: "dentist fri 3pm !1" → title "dentist", due Friday 15:00, priority 1.

A small, predictable parser for the phrases people actually type into a task box (rather than a
general date library, which also finds dates in phrases like "may the force"). Understood:

  dates     today, tonight, tomorrow (tmr, tmrw), next week, in 3 days / 2 weeks / 1 month,
            weekdays (fri, friday, next fri; "sat"/"sun" need "on", "next" or "this" in front),
            dec 20, 20 dec, december 20th, 12/20, 2026-12-20, the 1st / on the 15th
  times     3pm, 3:30pm, 15:00, noon, midnight, in 2 hours / 30 minutes,
            "at 6" (1–7 → PM, 8–11 → AM, 12 → noon)
  repeats   every day / weekday / week / month / year / friday …
  priority  !1 (highest), !2, !3

An optional "on", "at", "by" or "due" in front of a date or time is removed with it.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from dataclasses import dataclass
from typing import Literal, Optional

Repeat = Literal["daily", "weekdays", "weekly", "monthly", "yearly"]

WEEKDAYS = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}
# Short forms that are also everyday words: only count with "on", "next" or "this" in front.
AMBIGUOUS_WEEKDAYS = {"sat", "sun"}

MONTHS = {name: i for i in range(1, 13) for name in
          {calendar.month_name[i].lower(), calendar.month_abbr[i].lower()}}
MONTHS["sept"] = 9

_WD = "|".join(sorted(WEEKDAYS, key=len, reverse=True))
_MON = "|".join(sorted(MONTHS, key=len, reverse=True))
_PRE = r"(?:(?:on|at|by|due)\s+)?"  # optional connector, removed together with the date/time
_ORD = r"(?:st|nd|rd|th)?"


@dataclass
class Parsed:
    title: str
    due: Optional[dt.date] = None
    due_time: Optional[dt.time] = None
    priority: int = 0  # 0 = none, 1 = highest … 3
    repeat: Optional[Repeat] = None


def add_months(d: dt.date, months: int) -> dt.date:
    """Same day of the month, clamped to the month's length (Jan 31 + 1 month → Feb 28)."""
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    return d.replace(year=year, month=month, day=min(d.day, calendar.monthrange(year, month)[1]))


def next_weekday(today: dt.date, weekday: int, *, skip_week: bool = False) -> dt.date:
    """The next date with that weekday, today included.

    `skip_week` is "next fri": that weekday in next week (weeks start on Monday), so on a Tuesday
    "next monday" is six days away and "next friday" ten.
    """
    if skip_week:
        next_monday = today + dt.timedelta(days=7 - today.weekday())
        return next_monday + dt.timedelta(days=weekday)
    return today + dt.timedelta(days=(weekday - today.weekday()) % 7)


def _future_date(month: int, day: int, today: dt.date, year: Optional[int] = None) -> Optional[dt.date]:
    try:
        if year is not None:
            return dt.date(year if year > 100 else 2000 + year, month, day)
        d = dt.date(today.year, month, day)
        return d if d >= today else dt.date(today.year + 1, month, day)
    except ValueError:
        return None  # e.g. Feb 30: not a date, leave the words in the title


def _hour_ampm(h: int, ampm: Optional[str]) -> Optional[int]:
    if ampm:
        if not 1 <= h <= 12:
            return None
        return h % 12 + (12 if ampm == "pm" else 0)
    return h if 0 <= h <= 23 else None


class _Parser:
    def __init__(self, text: str, now: dt.datetime):
        self.text = text
        self.low = text.lower()
        self.now = now
        self.today = now.date()
        self.cut: list[tuple[int, int]] = []  # spans of `text` to remove from the title
        self.result = Parsed(title=text)

    def take(self, pattern: str) -> Optional[re.Match]:
        """Find `pattern` (case-insensitive, whole words) in text not already consumed."""
        for m in re.finditer(rf"(?<![\w!/:-])(?:{pattern})(?![\w/:-])", self.low):
            if not any(a < m.end() and m.start() < b for a, b in self.cut):
                return m
        return None

    def consume(self, m: re.Match) -> None:
        self.cut.append(m.span())

    # ---- pieces ----------------------------------------------------------------------------

    def priority(self) -> None:
        if m := self.take(r"!([1-3])"):
            self.result.priority = int(m.group(1))
            self.consume(m)

    def repeat(self) -> None:
        if m := self.take(rf"every\s+(day|weekday|week|month|year|{_WD})"):
            unit = m.group(1)
            if unit in WEEKDAYS:
                self.result.repeat = "weekly"
                self.result.due = next_weekday(self.today, WEEKDAYS[unit])
            else:
                self.result.repeat = {"day": "daily", "weekday": "weekdays", "week": "weekly",
                                      "month": "monthly", "year": "yearly"}[unit]  # type: ignore[assignment]
            self.consume(m)

    def time(self) -> None:
        r = self.result
        if m := self.take(r"in\s+(\d{1,3})\s*(hours?|hrs?|h|minutes?|mins?|m)"):
            n, unit = int(m.group(1)), m.group(2)
            at = self.now + (dt.timedelta(hours=n) if unit.startswith("h") else dt.timedelta(minutes=n))
            r.due, r.due_time = at.date(), at.time().replace(second=0, microsecond=0)
            self.consume(m)
            return
        if m := self.take(_PRE + r"(noon|midnight)"):
            r.due_time = dt.time(12) if m.group(1) == "noon" else dt.time(0)
            self.consume(m)
            return
        if m := self.take(_PRE + r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a|p)"):
            ampm = m.group(3)[0] + "m"
            hour = _hour_ampm(int(m.group(1)), ampm)
            minute = int(m.group(2) or 0)
            if hour is not None and minute < 60:
                r.due_time = dt.time(hour, minute)
                self.consume(m)
            return
        if m := self.take(_PRE + r"(\d{1,2}):(\d{2})"):
            hour, minute = int(m.group(1)), int(m.group(2))
            if hour < 24 and minute < 60:
                r.due_time = dt.time(hour, minute)
                self.consume(m)
            return
        if m := self.take(r"at\s+(\d{1,2})"):
            h = int(m.group(1))
            if 1 <= h <= 12:
                r.due_time = dt.time(12 if h == 12 else h + 12 if h <= 7 else h)
                self.consume(m)

    def date(self) -> None:
        r, today = self.result, self.today
        if m := self.take(_PRE + r"(today|tod|tonight|tomorrow|tmrw?|tmw)"):
            word = m.group(1)
            r.due = today if word in ("today", "tod", "tonight") else today + dt.timedelta(days=1)
            if word == "tonight" and r.due_time is None:
                r.due_time = dt.time(20)
            self.consume(m)
            return
        if m := self.take(r"next\s+week"):
            r.due = next_weekday(today + dt.timedelta(days=1), 0)  # the coming Monday
            self.consume(m)
            return
        if m := self.take(r"in\s+(\d{1,3})\s*(days?|d|weeks?|w|months?)"):
            n, unit = int(m.group(1)), m.group(2)
            r.due = (add_months(today, n) if unit.startswith("mo")
                     else today + dt.timedelta(days=n * (7 if unit.startswith("w") else 1)))
            self.consume(m)
            return
        if m := self.take(r"(\d{4})-(\d{2})-(\d{2})"):
            try:
                r.due = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                self.consume(m)
            except ValueError:
                pass
            return
        if m := self.take(_PRE + rf"({_MON})\.?\s+(\d{{1,2}}){_ORD}(?:,?\s+(\d{{4}}))?"):
            d = _future_date(MONTHS[m.group(1)], int(m.group(2)), today,
                             int(m.group(3)) if m.group(3) else None)
            if d:
                r.due = d
                self.consume(m)
            return
        if m := self.take(_PRE + rf"(\d{{1,2}}){_ORD}\s+(?:of\s+)?({_MON})\.?"):
            if d := _future_date(MONTHS[m.group(2)], int(m.group(1)), today):
                r.due = d
                self.consume(m)
            return
        if m := self.take(_PRE + r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?"):  # US style: month/day
            d = _future_date(int(m.group(1)), int(m.group(2)), today,
                             int(m.group(3)) if m.group(3) else None)
            if d:
                r.due = d
                self.consume(m)
            return
        if m := self.take(_PRE + r"the\s+(\d{1,2})(?:st|nd|rd|th)"):
            day = int(m.group(1))
            if 1 <= day <= 31:
                d = today.replace(day=min(day, calendar.monthrange(today.year, today.month)[1]))
                if d < today:
                    nxt = add_months(today.replace(day=1), 1)
                    d = nxt.replace(day=min(day, calendar.monthrange(nxt.year, nxt.month)[1]))
                r.due = d
                self.consume(m)
            return
        if m := self.take(rf"(?:(on|next|this)\s+)?({_WD})"):
            prefix, word = m.group(1), m.group(2)
            if word in AMBIGUOUS_WEEKDAYS and not prefix:
                return
            r.due = next_weekday(today, WEEKDAYS[word], skip_week=prefix == "next")
            self.consume(m)

    # ---- result ----------------------------------------------------------------------------

    def run(self) -> Parsed:
        self.priority()
        self.repeat()
        self.time()
        if self.result.due is None:
            self.date()
        r = self.result
        if r.due_time is not None and r.due is None:
            # A time on its own means today, or tomorrow if that time has already passed.
            r.due = self.today if r.due_time > self.now.time() else self.today + dt.timedelta(days=1)
        if r.repeat and r.due is None:
            r.due = self.today
        title = self.text
        for a, b in sorted(self.cut, reverse=True):
            title = title[:a] + " " + title[b:]
        title = re.sub(r"\s+", " ", title).strip(" ,;-")
        title = re.sub(r"\s+(on|at|by|due)$", "", title, flags=re.I)
        r.title = title or self.text.strip()
        return r


def parse(text: str, now: dt.datetime) -> Parsed:
    """Parse quick-add text. `now` is the current local time (naive or aware, in your zone)."""
    return _Parser(text, now.replace(tzinfo=None)).run()
