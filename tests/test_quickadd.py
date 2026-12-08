import datetime as dt

import pytest

from server.quickadd import add_months, parse

# Tuesday, December 8, 2026, 10:00
NOW = dt.datetime(2026, 12, 8, 10, 0)
D = dt.date
T = dt.time


@pytest.mark.parametrize("text, title, due, time", [
    # the examples from the plan
    ("dentist fri 3pm", "dentist", D(2026, 12, 11), T(15)),
    ("take out recycling", "take out recycling", None, None),
    # relative days
    ("call mom tomorrow", "call mom", D(2026, 12, 9), None),
    ("call mom tmrw", "call mom", D(2026, 12, 9), None),
    ("ship it today", "ship it", D(2026, 12, 8), None),
    ("watch game 7 tonight", "watch game 7", D(2026, 12, 8), T(20)),
    ("plan trip next week", "plan trip", D(2026, 12, 14), None),
    ("follow up in 3 days", "follow up", D(2026, 12, 11), None),
    ("renew lease in 2 weeks", "renew lease", D(2026, 12, 22), None),
    ("dentist checkup in 6 months", "dentist checkup", D(2027, 6, 8), None),
    # weekdays
    ("dentist friday at 3:30pm", "dentist", D(2026, 12, 11), T(15, 30)),
    ("meeting next monday 9am", "meeting", D(2026, 12, 14), T(9)),
    ("standup tue", "standup", D(2026, 12, 8), None),  # today is Tuesday
    ("standup next tue", "standup", D(2026, 12, 15), None),
    ("demo next fri", "demo", D(2026, 12, 18), None),  # Friday of next week
    ("brunch on sun", "brunch", D(2026, 12, 13), None),
    ("buy sun cream", "buy sun cream", None, None),  # "sun" alone is a word, not Sunday
    ("sat exam prep", "sat exam prep", None, None),
    # calendar dates
    ("renew passport dec 20", "renew passport", D(2026, 12, 20), None),
    ("renew passport December 20th", "renew passport", D(2026, 12, 20), None),
    ("party 31 dec", "party", D(2026, 12, 31), None),
    ("taxes by apr 15", "taxes", D(2027, 4, 15), None),  # already past this year → next year
    ("dinner 12/24", "dinner", D(2026, 12, 24), None),
    ("trip 2027-03-01", "trip", D(2027, 3, 1), None),
    ("pay rent on the 1st", "pay rent", D(2027, 1, 1), None),
    ("pay card the 15th", "pay card", D(2026, 12, 15), None),
    ("may the force be with you", "may the force be with you", None, None),
    ("feb 30 thing", "feb 30 thing", None, None),  # not a real date: left alone
    # times on their own
    ("gym at 6pm", "gym", D(2026, 12, 8), T(18)),
    ("gym at 6", "gym", D(2026, 12, 8), T(18)),
    ("coffee at 9", "coffee", D(2026, 12, 9), T(9)),  # 9 AM already passed → tomorrow
    ("lunch noon", "lunch", D(2026, 12, 8), T(12)),
    ("deploy 14:30", "deploy", D(2026, 12, 8), T(14, 30)),
    ("review PR in 2 hours", "review PR", D(2026, 12, 8), T(12)),
    ("stretch in 30 min", "stretch", D(2026, 12, 8), T(10, 30)),
    # words that only look like dates stay in the title
    ("read chapter 3", "read chapter 3", None, None),
    ("tomorrow", "tomorrow", D(2026, 12, 9), None),  # nothing else left: keep the text as the title
])
def test_dates_and_times(text, title, due, time):
    p = parse(text, NOW)
    assert (p.title, p.due, p.due_time) == (title, due, time)


@pytest.mark.parametrize("text, title, repeat, due", [
    ("take out recycling every tuesday", "take out recycling", "weekly", D(2026, 12, 8)),
    ("water plants every friday", "water plants", "weekly", D(2026, 12, 11)),
    ("vitamins every day", "vitamins", "daily", D(2026, 12, 8)),
    ("timesheet every weekday", "timesheet", "weekdays", D(2026, 12, 8)),
    ("pay rent every month on the 1st", "pay rent", "monthly", D(2027, 1, 1)),
    ("birthday card every year dec 20", "birthday card", "yearly", D(2026, 12, 20)),
])
def test_repeats(text, title, repeat, due):
    p = parse(text, NOW)
    assert (p.title, p.repeat, p.due) == (title, repeat, due)


def test_priority():
    p = parse("fix the leak !1 tomorrow", NOW)
    assert (p.title, p.priority, p.due) == ("fix the leak", 1, D(2026, 12, 9))
    assert parse("ship !3", NOW).priority == 3
    assert parse("wow!1", NOW).priority == 0  # only a standalone !1 counts


def test_add_months_clamps():
    assert add_months(D(2027, 1, 31), 1) == D(2027, 2, 28)
    assert add_months(D(2026, 12, 15), 1) == D(2027, 1, 15)
