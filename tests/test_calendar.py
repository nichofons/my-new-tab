import datetime as dt
from zoneinfo import ZoneInfo

import httpx

from conftest import EXT
from server.widgets.calendar import by_day, parse_events, week_of

LA = ZoneInfo("America/Los_Angeles")
URL = "https://calendar.google.com/calendar/ical/me%40example.com/private-abc/basic.ics"


def ics(*events: str, name: str = "Personal") -> bytes:
    body = "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//test//EN", f"X-WR-CALNAME:{name}", *events,
                        "END:VCALENDAR"])
    return body.encode()


def event(uid: str, *lines: str) -> str:
    return "\r\n".join(["BEGIN:VEVENT", f"UID:{uid}", "DTSTAMP:20261201T000000Z", *lines, "END:VEVENT"])


# The week of Thursday 2026-12-17.
WEEK = week_of(dt.date(2026, 12, 17), "monday")

FEED = ics(
    # Every Monday 9:00–9:30 Pacific, from long ago.
    event("standup", "SUMMARY:Standup", "DTSTART;TZID=America/Los_Angeles:20260105T090000",
          "DTEND;TZID=America/Los_Angeles:20260105T093000", "RRULE:FREQ=WEEKLY;BYDAY=MO"),
    # In UTC: 2026-12-17 01:00Z is Wednesday 17:00 in Los Angeles.
    event("utc", "SUMMARY:Call with  Tokyo", "DTSTART:20261217T010000Z", "DTEND:20261217T020000Z",
          "LOCATION:Zoom"),
    # All day Thursday to Saturday (end date is exclusive).
    event("trip", "SUMMARY:Trip", "DTSTART;VALUE=DATE:20261217", "DTEND;VALUE=DATE:20261220"),
    # Cancelled: left out.
    event("gone", "SUMMARY:Cancelled thing", "STATUS:CANCELLED", "DTSTART:20261218T180000Z",
          "DTEND:20261218T190000Z"),
    # Next week: left out.
    event("later", "SUMMARY:Next week", "DTSTART;VALUE=DATE:20261222"),
)


def test_week_of():
    assert WEEK[0] == dt.date(2026, 12, 14) and WEEK[-1] == dt.date(2026, 12, 20)  # Monday to Sunday
    sunday = week_of(dt.date(2026, 12, 17), "sunday")
    assert sunday[0] == dt.date(2026, 12, 13) and sunday[-1] == dt.date(2026, 12, 19)
    assert week_of(dt.date(2026, 12, 13), "sunday")[0] == dt.date(2026, 12, 13)  # a Sunday starts its own week
    assert week_of(dt.date(2026, 12, 13), "monday")[0] == dt.date(2026, 12, 7)


def test_parse_and_place_events():
    name, events = parse_events(FEED, WEEK, LA, 0)
    assert name == "Personal"
    days = {d.date: d.events for d in by_day(events, WEEK, LA)}
    assert [e.title for e in days[dt.date(2026, 12, 14)]] == ["Standup"]
    standup = days[dt.date(2026, 12, 14)][0]
    assert standup.start == dt.datetime(2026, 12, 14, 9, 0, tzinfo=LA) and not standup.allDay

    [call] = days[dt.date(2026, 12, 16)]
    assert call.title == "Call with Tokyo" and call.location == "Zoom" and call.start.hour == 17

    # The trip is on Thursday, Friday and Saturday, ahead of timed events; nothing cancelled or from next week.
    for d in (17, 18, 19):
        assert [e.title for e in days[dt.date(2026, 12, d)]] == ["Trip"]
        assert days[dt.date(2026, 12, d)][0].allDay
    assert days[dt.date(2026, 12, 20)] == []


def test_calendar_needs_setup(client, monkeypatch):
    monkeypatch.delenv("CALENDAR_ICS_URLS", raising=False)
    data = client.get("/api/widgets/calendar?refresh=true", headers=EXT).json()["data"]
    assert data["setupNeeded"] is True and len(data["days"]) == 7 and data["calendars"] == []


def test_calendar_from_secret_address(client, monkeypatch):
    today = dt.datetime.now(ZoneInfo(client.app.state.config.timezone)).date()
    stamp = today.strftime("%Y%m%d")
    feed = ics(event("today", "SUMMARY:Lunch", f"DTSTART;TZID=America/Los_Angeles:{stamp}T120000",
                     f"DTEND;TZID=America/Los_Angeles:{stamp}T130000"), name="Work")
    monkeypatch.setenv("CALENDAR_ICS_URLS", f"{URL}, webcal://example.com/broken.ics")
    client.mock.get(URL).mock(return_value=httpx.Response(200, content=feed))
    client.mock.get("https://example.com/broken.ics").mock(return_value=httpx.Response(404))

    entry = client.get("/api/widgets/calendar?refresh=true", headers=EXT).json()
    data = entry["data"]
    assert entry["error"] is None and data["setupNeeded"] is False
    assert data["calendars"] == ["Work", "Calendar 2"] and data["failed"] == ["Calendar 2"]
    assert data["today"] == today.isoformat()
    [day] = [d for d in data["days"] if d["date"] == today.isoformat()]
    assert [e["title"] for e in day["events"]] == ["Lunch"]


def test_calendar_hidden_in_privacy_mode(client, monkeypatch):
    monkeypatch.setenv("CALENDAR_ICS_URLS", URL)
    client.mock.get(URL).mock(return_value=httpx.Response(200, content=FEED))
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    entry = client.get("/api/bootstrap", headers=EXT).json()["widgets"]["calendar"]
    assert entry["hidden"] is True and entry["data"] is None
