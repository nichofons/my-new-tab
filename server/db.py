"""SQLite storage. One file in data/, created on first run."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from .config import DATA_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS cache (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,      -- JSON
    updated_at REAL NOT NULL       -- unix seconds
);
"""


def connect(path: Path | None = None) -> sqlite3.Connection:
    if path is None and os.environ.get("NEWTAB_DB"):  # e.g. a scratch database for trying things out
        path = Path(os.environ["NEWTAB_DB"])
    if path is None:
        DATA_DIR.mkdir(exist_ok=True)
        path = DATA_DIR / "newtab.db"
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn
