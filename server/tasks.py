"""Tasks: storage in SQLite, repeats, and the models the API and page use.

Every task belongs to a list. "local" tasks live only here; tasks from a sync app (Phase 2b) keep
their remote id and are matched up by the sync adapter. Deletes are soft (a `deleted` flag), so a
future sync can tell the other app what was removed.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
import time
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .quickadd import Repeat, add_months

Priority = Literal[0, 1, 2, 3]

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY,
    title      TEXT NOT NULL,
    notes      TEXT NOT NULL DEFAULT '',
    due        TEXT,                 -- YYYY-MM-DD
    due_time   TEXT,                 -- HH:MM, only with a due date
    priority   INTEGER NOT NULL DEFAULT 0,
    repeat     TEXT,                 -- daily | weekdays | weekly | monthly | yearly
    done       INTEGER NOT NULL DEFAULT 0,
    done_at    REAL,
    next_id    INTEGER,              -- the repeat this task created when completed
    list       TEXT NOT NULL DEFAULT 'local',
    remote_id  TEXT,                 -- id in the sync app (Phase 2b)
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    deleted    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS tasks_open ON tasks (deleted, done, due);
"""


class Task(BaseModel):
    id: int
    title: str
    notes: str = ""
    due: Optional[dt.date] = None
    dueTime: Optional[dt.time] = None
    priority: Priority = 0
    repeat: Optional[Repeat] = None
    done: bool = False
    doneAt: Optional[float] = None
    list: str = "local"
    createdAt: float
    updatedAt: float


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    notes: str = Field(default="", max_length=10_000)
    due: Optional[dt.date] = None
    dueTime: Optional[dt.time] = None
    priority: Priority = 0
    repeat: Optional[Repeat] = None


class TaskUpdate(BaseModel):
    """Partial update: only the fields you send change. Send null to clear due, dueTime or repeat."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=10_000)
    due: Optional[dt.date] = None
    dueTime: Optional[dt.time] = None
    priority: Optional[Priority] = None
    repeat: Optional[Repeat] = None


def next_due(due: dt.date, repeat: Repeat, today: dt.date) -> dt.date:
    """The repeat's next due date after `due`, and not in the past.

    Counted from the due date, not from when you tick it off, so "every friday" stays on Fridays.
    If you're behind (a daily task three days overdue), it skips ahead to today.
    """
    def step(d: dt.date) -> dt.date:
        if repeat == "daily":
            return d + dt.timedelta(days=1)
        if repeat == "weekdays":
            d += dt.timedelta(days=1)
            while d.weekday() >= 5:
                d += dt.timedelta(days=1)
            return d
        if repeat == "weekly":
            return d + dt.timedelta(days=7)
        if repeat == "monthly":
            return add_months(due, months=_months_between(due, d) + 1)  # keep the original day (31st)
        return add_months(due, months=_months_between(due, d) + 12)

    d = step(due)
    while d < today:
        d = step(d)
    return d


def _months_between(a: dt.date, b: dt.date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month)


def _row_to_task(row: sqlite3.Row) -> Task:
    return Task(
        id=row["id"], title=row["title"], notes=row["notes"],
        due=row["due"], dueTime=row["due_time"], priority=row["priority"], repeat=row["repeat"],
        done=bool(row["done"]), doneAt=row["done_at"], list=row["list"],
        createdAt=row["created_at"], updatedAt=row["updated_at"],
    )


class TaskStore:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        conn.executescript(SCHEMA)

    def _query(self, sql: str, args: tuple = ()) -> list[Task]:
        cur = self.conn.execute(sql, args)
        cur.row_factory = sqlite3.Row
        return [_row_to_task(r) for r in cur.fetchall()]

    def get(self, task_id: int) -> Optional[Task]:
        rows = self._query("SELECT * FROM tasks WHERE id = ? AND deleted = 0", (task_id,))
        return rows[0] if rows else None

    def list(self, done_since: Optional[float] = None) -> list[Task]:
        """Open tasks, plus tasks completed since `done_since` (so today's ticks stay visible)."""
        return self._query(
            "SELECT * FROM tasks WHERE deleted = 0 AND (done = 0 OR done_at >= ?) "
            "ORDER BY done, due IS NULL, due, due_time IS NULL, due_time, "
            "CASE priority WHEN 0 THEN 9 ELSE priority END, id",
            (done_since if done_since is not None else time.time() + 1,),
        )

    def create(self, t: TaskCreate, list_name: str = "local") -> Task:
        now = time.time()
        cur = self.conn.execute(
            "INSERT INTO tasks (title, notes, due, due_time, priority, repeat, list, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (t.title.strip(), t.notes, _iso(t.due), _hhmm(t.dueTime if t.due else None),
             t.priority, t.repeat, list_name, now, now),
        )
        self.conn.commit()
        return self.get(cur.lastrowid)  # type: ignore[return-value]

    def update(self, task_id: int, changes: TaskUpdate) -> Optional[Task]:
        fields = changes.model_dump(exclude_unset=True)
        if not self.get(task_id):
            return None
        column = {"title": "title", "notes": "notes", "due": "due", "dueTime": "due_time",
                  "priority": "priority", "repeat": "repeat"}
        sets, args = [], []
        for key, value in fields.items():
            if key == "title":
                value = value.strip()
            elif key == "due":
                value = _iso(value)
            elif key == "dueTime":
                value = _hhmm(value)
            sets.append(f"{column[key]} = ?")
            args.append(value)
        if "due" in fields and fields["due"] is None:
            sets.append("due_time = NULL")  # no time without a date
        if sets:
            sets.append("updated_at = ?")
            args.append(time.time())
            self.conn.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id = ?", (*args, task_id))
            self.conn.commit()
        return self.get(task_id)

    def complete(self, task_id: int, done: bool, today: dt.date) -> tuple[Optional[Task], Optional[Task]]:
        """Tick a task off (or back on). Returns (task, the next repeat if one was created)."""
        task = self.get(task_id)
        if task is None or task.done == done:
            return task, None
        now = time.time()
        next_task = None
        if done:
            if task.repeat and task.due:
                next_task = self.create(TaskCreate(
                    title=task.title, notes=task.notes, due=next_due(task.due, task.repeat, today),
                    dueTime=task.dueTime, priority=task.priority, repeat=task.repeat), task.list)
            self.conn.execute(
                "UPDATE tasks SET done = 1, done_at = ?, next_id = ?, updated_at = ? WHERE id = ?",
                (now, next_task.id if next_task else None, now, task_id))
        else:
            # Un-ticking takes back the repeat it created, as long as you haven't touched that one.
            row = self.conn.execute("SELECT next_id FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if row and row[0]:
                self.conn.execute(
                    "UPDATE tasks SET deleted = 1, updated_at = ? "
                    "WHERE id = ? AND done = 0 AND updated_at = created_at", (now, row[0]))
            self.conn.execute(
                "UPDATE tasks SET done = 0, done_at = NULL, next_id = NULL, updated_at = ? WHERE id = ?",
                (now, task_id))
        self.conn.commit()
        return self.get(task_id), next_task

    def delete(self, task_id: int) -> bool:
        cur = self.conn.execute(
            "UPDATE tasks SET deleted = 1, updated_at = ? WHERE id = ? AND deleted = 0",
            (time.time(), task_id))
        self.conn.commit()
        return cur.rowcount > 0


def _iso(d: Optional[dt.date]) -> Optional[str]:
    return d.isoformat() if d else None


def _hhmm(t: Optional[dt.time]) -> Optional[str]:
    return t.strftime("%H:%M") if t else None
