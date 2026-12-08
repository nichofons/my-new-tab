"""Streaming privacy mode (PLAN.md §2.2): is it on, why, and who needs to know.

Privacy mode is on when:
  - you forced it on (manual "on"), or
  - manual is "auto" and OBS reports a configured output (stream, recording, virtual camera) as live.

Failing safe: if OBS was live and the connection to it drops, it still counts as live until OBS
reconnects and says otherwise. The last known live state is kept in SQLite, so a server restart in
the middle of a stream also stays private.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from typing import Literal, Optional

from pydantic import BaseModel

from .config import ObsTrigger, PrivacyConfig, PrivacyLevel

ManualMode = Literal["auto", "on", "off"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL      -- JSON
);
"""


class ObsStatus(BaseModel):
    enabled: bool
    connected: bool
    #: True while connected and live, the last known value while disconnected, None if never known.
    streaming: Optional[bool] = None
    recording: Optional[bool] = None
    virtualcam: Optional[bool] = None
    error: Optional[str] = None


class PrivacyInfo(BaseModel):
    active: bool
    #: Why it's on or off, for the page's indicator and for debugging.
    reason: Literal["manual-on", "manual-off", "obs-live", "obs-unconfirmed", "off"]
    manual: ManualMode
    obs: ObsStatus
    showIndicator: bool
    hiddenWidgets: Literal["placeholder", "remove"]


class PrivacyState:
    def __init__(self, conn: sqlite3.Connection, config: PrivacyConfig):
        self.conn = conn
        self.config = config
        conn.executescript(SCHEMA)
        saved = self._load()
        self.manual: ManualMode = saved.get("manual", "auto")
        # Output states as last reported by OBS (kept across disconnects and restarts).
        self.outputs: dict[ObsTrigger, Optional[bool]] = {
            "streaming": saved.get("streaming"),
            "recording": saved.get("recording"),
            "virtualcam": saved.get("virtualcam"),
        }
        self.obs_connected = False
        self.obs_error: Optional[str] = None
        self._subscribers: set[asyncio.Queue[PrivacyInfo]] = set()

    # ---- persistence -------------------------------------------------------------------------

    def _load(self) -> dict:
        row = self.conn.execute("SELECT value FROM kv WHERE key = 'privacy'").fetchone()
        return json.loads(row[0]) if row else {}

    def _save(self) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO kv (key, value) VALUES ('privacy', ?)",
            (json.dumps({"manual": self.manual, **self.outputs}),),
        )
        self.conn.commit()

    # ---- the decision ------------------------------------------------------------------------

    def _obs_live(self) -> bool:
        if not self.config.obs.enabled:
            return False
        # Disconnected keeps the last known values, so a dropped connection mid-stream stays live.
        return any(self.outputs.get(t) for t in self.config.obs.triggers)

    def info(self) -> PrivacyInfo:
        live = self._obs_live()
        if self.manual == "on":
            active, reason = True, "manual-on"
        elif self.manual == "off":
            active, reason = False, "manual-off"
        elif live:
            active, reason = True, ("obs-live" if self.obs_connected else "obs-unconfirmed")
        else:
            active, reason = False, "off"
        return PrivacyInfo(
            active=active,
            reason=reason,
            manual=self.manual,
            obs=ObsStatus(
                enabled=self.config.obs.enabled,
                connected=self.obs_connected,
                error=self.obs_error,
                **self.outputs,
            ),
            showIndicator=self.config.showIndicator,
            hiddenWidgets=self.config.hiddenWidgets,
        )

    @property
    def active(self) -> bool:
        return self.info().active

    def level_for(self, widget_id: str, default: PrivacyLevel) -> PrivacyLevel:
        return self.config.widgets.get(widget_id, default)

    # ---- changes -----------------------------------------------------------------------------

    def set_manual(self, mode: ManualMode) -> None:
        self.manual = mode
        self._changed()

    def set_output(self, output: ObsTrigger, live: bool) -> None:
        was_live = bool(self.outputs.get(output))
        self.outputs[output] = live
        # A new stream starting cancels an earlier manual "off", so you can't go live unprotected
        # because of an override you forgot about.
        if live and not was_live and self.manual == "off" and output in self.config.obs.triggers:
            self.manual = "auto"
        self._changed()

    def set_obs_connection(self, connected: bool, error: Optional[str] = None) -> None:
        self.obs_connected = connected
        self.obs_error = error
        self._changed()

    def _changed(self) -> None:
        self._save()
        info = self.info()
        for q in list(self._subscribers):
            q.put_nowait(info)

    # ---- live updates for /api/events ----------------------------------------------------------

    def subscribe(self) -> asyncio.Queue[PrivacyInfo]:
        q: asyncio.Queue[PrivacyInfo] = asyncio.Queue()
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[PrivacyInfo]) -> None:
        self._subscribers.discard(q)
