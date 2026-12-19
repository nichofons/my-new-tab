import datetime as dt
from zoneinfo import ZoneInfo

import httpx

from conftest import EXT
from server.widgets.calendar import HOLIDAYS_URL, by_day, days_around, parse_events

LA = ZoneInfo("America/Los_Angeles")
URL = "https://calendar.google.com/calendar/ical/me%40example.com/private-abc/basic.ics"


def ics(*events: str, name: str = "Personal") -> bytes:
    body = "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//test//EN", f"X-WR-CALNAME:{name}", *events,
                        "END:VCALENDAR"])
    return body.encode()


def event(uid: str, *lines: str) -> str:
    return "\r\n".join(["BEGIN:VEVENT", f"UID:{uid}", "DTSTAMP:20261201T000000Z", *lines, "END:VEVENT"])


# Around Thursday 2026-12-17: Monday 14th to Sunday 20th.
WEEK = days_around(dt.date(2026, 12, 17))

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
    # Past the last day shown (Sunday 20th): left out.
    event("later", "SUMMARY:Next week", "DTSTART;VALUE=DATE:20261222"),
)


def test_days_around():
    assert WEEK[0] == dt.date(2026, 12, 14) and WEEK[3] == dt.date(2026, 12, 17) and WEEK[-1] == dt.date(2026, 12, 20)
    # Across a month and a year end, today always in the middle.
    days = days_around(dt.date(2027, 1, 1))
    assert days[0] == dt.date(2026, 12, 29) and days[3] == dt.date(2027, 1, 1) and days[-1] == dt.date(2027, 1, 4)
    assert len(days) == 7


def test_parse_and_place_events():
    name, events = parse_events(FEED, WEEK, LA, 0)
    assert name == "Personal"
    days = {d.date: d.events for d in by_day(events, WEEK, LA)}
    assert [e.title for e in days[dt.date(2026, 12, 14)]] == ["Standup"]
    standup = days[dt.date(2026, 12, 14)][0]
    assert standup.start == dt.datetime(2026, 12, 14, 9, 0, tzinfo=LA) and not standup.allDay

    [call] = days[dt.date(2026, 12, 16)]
    assert call.title == "Call with Tokyo" and call.location == "Zoom" and call.start.hour == 17

    # The trip is on Thursday, Friday and Saturday, ahead of timed events; nothing cancelled or past the strip.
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


def test_private_calendars_hidden_in_privacy_mode(client, monkeypatch):
    today = dt.datetime.now(ZoneInfo(client.app.state.config.timezone)).date()
    stamp = today.strftime("%Y%m%d")
    personal = ics(event("dr", "SUMMARY:Doctor", f"DTSTART;TZID=America/Los_Angeles:{stamp}T090000",
                         f"DTEND;TZID=America/Los_Angeles:{stamp}T100000"), name="Personal")
    streams = ics(event("st", "SUMMARY:Stream", f"DTSTART;TZID=America/Los_Angeles:{stamp}T180000",
                        f"DTEND;TZID=America/Los_Angeles:{stamp}T210000"), name="Streams")
    other = "https://example.com/streams.ics"
    monkeypatch.setenv("CALENDAR_ICS_URLS", f"{URL},{other}")
    client.mock.get(URL).mock(return_value=httpx.Response(200, content=personal))
    client.mock.get(other).mock(return_value=httpx.Response(200, content=streams))
    client.app.state.config.calendar.safeOnStream = ["Streams"]
    client.app.state.config.calendar.busyOnStream = []  # the example config has Personal as busy-only
    client.get("/api/widgets/calendar?refresh=true", headers=EXT)

    def todays(entry):
        [day] = [d for d in entry["data"]["days"] if d["date"] == today.isoformat()]
        return [e["title"] for e in day["events"]]

    normal = client.get("/api/widgets/calendar", headers=EXT).json()
    assert todays(normal) == ["Doctor", "Stream"] and normal["data"]["safe"] == [False, True]

    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    live = client.get("/api/bootstrap", headers=EXT).json()["widgets"]["calendar"]
    assert live["hidden"] is False and todays(live) == ["Stream"]
    assert live["data"]["calendars"] == ["", "Streams"] and live["data"]["hiddenCalendars"] == 1
    assert "Doctor" not in str(live) and "Personal" not in str(live)


def test_hide_level_still_hides_every_calendar(client, monkeypatch):
    monkeypatch.setenv("CALENDAR_ICS_URLS", URL)
    client.mock.get(URL).mock(return_value=httpx.Response(200, content=FEED))
    client.app.state.privacy.config.widgets["calendar"] = "hide"
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    entry = client.get("/api/bootstrap", headers=EXT).json()["widgets"]["calendar"]
    assert entry["hidden"] is True and entry["data"] is None


def test_us_holidays_on_by_default_and_shown_on_stream(client, monkeypatch):
    today = dt.datetime.now(ZoneInfo(client.app.state.config.timezone)).date()
    stamp = today.strftime("%Y%m%d")
    holidays = ics(event("h", "SUMMARY:Some Holiday", f"DTSTART;VALUE=DATE:{stamp}"), name="Holidays in United States")
    personal = ics(event("dr", "SUMMARY:Doctor", f"DTSTART;TZID=America/Los_Angeles:{stamp}T090000",
                         f"DTEND;TZID=America/Los_Angeles:{stamp}T100000"), name="Personal")
    monkeypatch.setenv("CALENDAR_ICS_URLS", URL)
    client.mock.get(URL).mock(return_value=httpx.Response(200, content=personal))
    client.mock.get(HOLIDAYS_URL).mock(return_value=httpx.Response(200, content=holidays))
    client.app.state.config.calendar.holidays = True
    client.app.state.config.calendar.busyOnStream = []
    data = client.get("/api/widgets/calendar?refresh=true", headers=EXT).json()["data"]
    assert data["calendars"] == ["Personal", "Holidays in United States"]  # yours first: colours don't change
    assert data["holidays"] == "Holidays in United States" and data["safe"] == [False, True]

    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    live = client.get("/api/bootstrap", headers=EXT).json()["widgets"]["calendar"]["data"]
    [day] = [d for d in live["days"] if d["date"] == today.isoformat()]
    assert [e["title"] for e in day["events"]] == ["Some Holiday"]


def test_holidays_alone_still_ask_for_your_calendar(client, monkeypatch):
    monkeypatch.delenv("CALENDAR_ICS_URLS", raising=False)
    client.mock.get(HOLIDAYS_URL).mock(return_value=httpx.Response(200, content=ics(name="Holidays in United States")))
    client.app.state.config.calendar.holidays = True
    data = client.get("/api/widgets/calendar?refresh=true", headers=EXT).json()["data"]
    assert data["setupNeeded"] is True and data["calendars"] == ["Holidays in United States"]


def test_add_and_remove_calendars_one_at_a_time(client, monkeypatch):
    other = "https://example.com/streams.ics"
    monkeypatch.delenv("CALENDAR_ICS_URLS", raising=False)
    client.mock.get(URL).mock(return_value=httpx.Response(200, content=ics(name="Personal")))
    client.mock.get(other).mock(return_value=httpx.Response(200, content=ics(name="Streams")))

    assert client.get("/api/settings/calendars", headers=EXT).json() == []
    r = client.post("/api/settings/calendars", json={"url": URL}, headers=EXT)
    assert r.status_code == 200 and [c["name"] for c in r.json()] == ["Personal"]
    r = client.post("/api/settings/calendars", json={"url": " webcal://example.com/streams.ics "}, headers=EXT)
    assert [c["name"] for c in r.json()] == ["Personal", "Streams"]
    assert URL not in r.text  # addresses are secret: only names go to the page

    assert client.post("/api/settings/calendars", json={"url": URL}, headers=EXT).status_code == 409
    assert client.post("/api/settings/calendars", json={"url": "not a calendar"}, headers=EXT).status_code == 422

    r = client.delete("/api/settings/calendars/0", headers=EXT)
    assert [c["name"] for c in r.json()] == ["Streams"]
    assert client.delete("/api/settings/calendars/5", headers=EXT).status_code == 404
    data = client.get("/api/widgets/calendar", headers=EXT).json()["data"]
    assert data["calendars"] == ["Streams"]


def test_semicolons_separate_calendars_too(monkeypatch):
    from server.widgets.calendar import calendar_urls
    monkeypatch.setenv("CALENDAR_ICS_URLS", f"{URL};https://example.com/b.ics, https://example.com/c.ics")
    assert calendar_urls() == [URL, "https://example.com/b.ics", "https://example.com/c.ics"]


def test_busy_only_calendars_show_times_not_titles(client, monkeypatch):
    today = dt.datetime.now(ZoneInfo(client.app.state.config.timezone)).date()
    stamp = today.strftime("%Y%m%d")
    personal = ics(event("dr", "SUMMARY:Doctor", "LOCATION:Clinic",
                         f"DTSTART;TZID=America/Los_Angeles:{stamp}T090000",
                         f"DTEND;TZID=America/Los_Angeles:{stamp}T100000"), name="Personal")
    other = "https://example.com/secret.ics"
    secret = ics(event("x", "SUMMARY:Secret thing", f"DTSTART;TZID=America/Los_Angeles:{stamp}T120000",
                       f"DTEND;TZID=America/Los_Angeles:{stamp}T130000"), name="Secret")
    monkeypatch.setenv("CALENDAR_ICS_URLS", f"{URL},{other}")
    client.mock.get(URL).mock(return_value=httpx.Response(200, content=personal))
    client.mock.get(other).mock(return_value=httpx.Response(200, content=secret))
    client.app.state.config.calendar.busyOnStream = ["Personal"]
    client.get("/api/widgets/calendar?refresh=true", headers=EXT)

    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    live = client.get("/api/bootstrap", headers=EXT).json()["widgets"]["calendar"]
    [day] = [d for d in live["data"]["days"] if d["date"] == today.isoformat()]
    [ev] = day["events"]
    assert ev["title"] == "Busy" and ev["location"] == "" and ev["start"].endswith("09:00:00-08:00")
    assert live["data"]["calendars"] == ["", ""] and live["data"]["hiddenCalendars"] == 1
    for word in ("Doctor", "Clinic", "Personal", "Secret"):
        assert word not in str(live)
