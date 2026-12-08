import datetime as dt
import sqlite3

import pytest

from server.tasks import TaskCreate, TaskStore, TaskUpdate, next_due

D = dt.date
TODAY = D(2026, 12, 8)  # a Tuesday


@pytest.fixture
def store():
    return TaskStore(sqlite3.connect(":memory:"))


@pytest.mark.parametrize("due, repeat, today, expected", [
    (D(2026, 12, 8), "daily", TODAY, D(2026, 12, 9)),
    (D(2026, 12, 5), "daily", TODAY, D(2026, 12, 8)),        # behind: catches up to today
    (D(2026, 12, 11), "weekdays", TODAY, D(2026, 12, 14)),   # Friday → Monday
    (D(2026, 12, 8), "weekly", TODAY, D(2026, 12, 15)),
    (D(2026, 11, 10), "weekly", TODAY, D(2026, 12, 8)),      # stays on Tuesdays
    (D(2026, 12, 1), "monthly", TODAY, D(2027, 1, 1)),
    (D(2027, 1, 31), "monthly", D(2027, 1, 31), D(2027, 2, 28)),
    (D(2027, 2, 28), "monthly", D(2027, 2, 28), D(2027, 3, 28)),
    (D(2026, 12, 20), "yearly", TODAY, D(2027, 12, 20)),
])
def test_next_due(due, repeat, today, expected):
    assert next_due(due, repeat, today) == expected


def test_month_end_repeat_keeps_the_31st():
    # Jan 31 → Feb 28 → Mar 31: counting from the original day, not the clamped one.
    assert next_due(D(2027, 1, 31), "monthly", D(2027, 3, 1)) == D(2027, 3, 31)


def test_create_list_and_order(store):
    store.create(TaskCreate(title="later", due=D(2026, 12, 20)))
    store.create(TaskCreate(title="no date"))
    store.create(TaskCreate(title="today 3pm", due=TODAY, dueTime=dt.time(15)))
    store.create(TaskCreate(title="today urgent", due=TODAY, priority=1))
    titles = [t.title for t in store.list()]
    assert titles == ["today 3pm", "today urgent", "later", "no date"]


def test_time_needs_a_date(store):
    t = store.create(TaskCreate(title="x", dueTime=dt.time(9)))
    assert t.due is None and t.dueTime is None
    t = store.update(store.create(TaskCreate(title="y", due=TODAY, dueTime=dt.time(9))).id,
                     TaskUpdate(due=None))
    assert t.due is None and t.dueTime is None


def test_partial_update(store):
    t = store.create(TaskCreate(title="  draft  ", due=TODAY, priority=2))
    assert t.title == "draft"
    t2 = store.update(t.id, TaskUpdate(title="final"))
    assert (t2.title, t2.due, t2.priority) == ("final", TODAY, 2)
    assert t2.updatedAt >= t.updatedAt
    assert store.update(999, TaskUpdate(title="nope")) is None


def test_complete_and_reopen(store):
    t = store.create(TaskCreate(title="once"))
    done, nxt = store.complete(t.id, True, TODAY)
    assert done.done and done.doneAt and nxt is None
    assert store.list() == []                                  # hidden from the open list…
    assert [x.title for x in store.list(done_since=0)] == ["once"]  # …unless asked for
    reopened, _ = store.complete(t.id, False, TODAY)
    assert not reopened.done and reopened.doneAt is None


def test_completing_a_repeat_creates_the_next(store):
    t = store.create(TaskCreate(title="recycling", due=TODAY, repeat="weekly", priority=2))
    _, nxt = store.complete(t.id, True, TODAY)
    assert (nxt.title, nxt.due, nxt.repeat, nxt.priority) == ("recycling", D(2026, 12, 15), "weekly", 2)
    # Un-ticking takes the untouched repeat back.
    store.complete(t.id, False, TODAY)
    assert store.get(nxt.id) is None
    assert [x.title for x in store.list()] == ["recycling"]


def test_untick_keeps_a_repeat_you_edited(store):
    t = store.create(TaskCreate(title="plants", due=TODAY, repeat="daily"))
    _, nxt = store.complete(t.id, True, TODAY)
    store.update(nxt.id, TaskUpdate(notes="use the blue can"))
    store.complete(t.id, False, TODAY)
    assert store.get(nxt.id) is not None


def test_delete_is_soft(store):
    t = store.create(TaskCreate(title="gone"))
    assert store.delete(t.id) and not store.delete(t.id)
    assert store.get(t.id) is None
    row = store.conn.execute("SELECT deleted FROM tasks WHERE id = ?", (t.id,)).fetchone()
    assert row == (1,)  # kept for a future sync to see
