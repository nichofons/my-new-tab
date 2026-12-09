"""Which of your hand-picked Twitch channels are live.

Uses the Helix API with an app access token (client credentials), so no Twitch login is needed:
register a free app at dev.twitch.tv and put its ID and secret in .env.
Thumbnails and avatars are served through this server (/api/twitch/...), like news images.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
import sqlite3
import time
from typing import Optional

from pydantic import BaseModel

from ..config import twitch_credentials
from .base import Widget, WidgetContext

log = logging.getLogger(__name__)

TOKEN_URL = "https://id.twitch.tv/oauth2/token"
HELIX = "https://api.twitch.tv/helix"
BATCH = 100  # Helix takes up to 100 logins per call
USERS_KEY = "twitch-users"  # cache key for channel names and avatars, which rarely change
USERS_TTL = 86400
LOGIN = re.compile(r"^[a-z0-9_]{1,25}$")
THUMB_URL = "https://static-cdn.jtvnw.net/previews-ttv/live_user_{login}-440x248.jpg"


class TwitchChannel(BaseModel):
    login: str
    name: str  # display name, e.g. "CoolStreamer"
    avatar: Optional[str] = None  # path on this server
    live: bool = False
    title: str = ""
    game: str = ""
    viewers: int = 0
    startedAt: Optional[dt.datetime] = None
    thumbnail: Optional[str] = None  # path on this server, only while live


class TwitchData(BaseModel):
    channels: list[TwitchChannel]  # live ones first (most viewers first), then the rest in config order
    setupNeeded: bool = False  # no client ID/secret in .env
    unknown: list[str] = []  # names in config.json that aren't Twitch channels


def normalize(name: str) -> str:
    """'https://www.twitch.tv/Foo', '@Foo' or 'Foo' → 'foo'."""
    name = name.strip().lower()
    name = re.sub(r"^(https?://)?(www\.|m\.)?twitch\.tv/", "", name)
    return name.lstrip("@").strip("/")


def channel_logins(channels: list[str]) -> tuple[list[str], list[str]]:
    """(valid logins in config order without repeats, invalid entries)."""
    good: list[str] = []
    bad: list[str] = []
    for raw in channels:
        login = normalize(raw)
        if not LOGIN.match(login):
            bad.append(raw)
        elif login not in good:
            good.append(login)
    return good, bad


def _batches(items: list[str]) -> list[list[str]]:
    return [items[i:i + BATCH] for i in range(0, len(items), BATCH)]


def load_users(db: sqlite3.Connection) -> tuple[dict[str, dict], float]:
    """{login: {"name", "avatarUrl"}} as last fetched, and when."""
    row = db.execute("SELECT value, updated_at FROM cache WHERE key = ?", (USERS_KEY,)).fetchone()
    return (json.loads(row[0]), row[1]) if row else ({}, 0.0)


def _save_users(db: sqlite3.Connection, users: dict[str, dict]) -> None:
    db.execute(
        "INSERT INTO cache (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (USERS_KEY, json.dumps(users), time.time()),
    )
    db.commit()


def avatar_url(db: sqlite3.Connection, login: str) -> Optional[str]:
    url = load_users(db)[0].get(login, {}).get("avatarUrl")
    # Only Twitch's own image CDN, whatever the API said.
    return url if url and url.startswith("https://static-cdn.jtvnw.net/") else None


class TwitchAuthError(RuntimeError):
    pass


class TwitchWidget(Widget):
    id = "twitch"
    ttl = 120  # 2 minutes
    model = TwitchData
    privacy = "public"

    def __init__(self) -> None:
        self._token: Optional[str] = None
        self._token_expires = 0.0

    def redact(self, data: TwitchData) -> TwitchData:
        return data  # nothing personal; only used if config.json sets twitch to "redact"

    async def _get_token(self, ctx: WidgetContext, creds: tuple[str, str]) -> str:
        if self._token and time.time() < self._token_expires - 300:
            return self._token
        r = await ctx.http.post(TOKEN_URL, data={
            "client_id": creds[0], "client_secret": creds[1], "grant_type": "client_credentials",
        })
        if r.status_code in (400, 401, 403):
            raise TwitchAuthError("Twitch didn't accept TWITCH_CLIENT_ID / TWITCH_CLIENT_SECRET")
        r.raise_for_status()
        body = r.json()
        self._token = body["access_token"]
        self._token_expires = time.time() + float(body.get("expires_in", 3600))
        return self._token

    async def _helix(self, ctx: WidgetContext, creds: tuple[str, str], path: str,
                     params: list[tuple[str, str]]) -> list[dict]:
        for attempt in range(2):
            token = await self._get_token(ctx, creds)
            r = await ctx.http.get(f"{HELIX}/{path}", params=params,
                                   headers={"Client-Id": creds[0], "Authorization": f"Bearer {token}"})
            if r.status_code == 401 and attempt == 0:  # token revoked or expired early: get a new one
                self._token = None
                continue
            r.raise_for_status()
            return r.json().get("data", [])
        raise TwitchAuthError("Twitch keeps rejecting the app token")

    async def _users(self, ctx: WidgetContext, creds: tuple[str, str], logins: list[str]) -> dict[str, dict]:
        users, updated = load_users(ctx.db)
        if set(logins) <= set(users) and time.time() - updated < USERS_TTL:
            return users
        fresh: dict[str, dict] = {}
        for batch in _batches(logins):
            for u in await self._helix(ctx, creds, "users", [("login", l) for l in batch]):
                fresh[u["login"].lower()] = {"name": u.get("display_name") or u["login"],
                                             "avatarUrl": u.get("profile_image_url")}
        _save_users(ctx.db, fresh)
        return fresh

    async def fetch(self, ctx: WidgetContext) -> TwitchData:
        logins, invalid = channel_logins(ctx.config.twitch.channels)
        creds = twitch_credentials()
        if creds is None:
            return TwitchData(channels=[TwitchChannel(login=l, name=l) for l in logins],
                              setupNeeded=True, unknown=invalid)
        if not logins:
            return TwitchData(channels=[], unknown=invalid)

        users = await self._users(ctx, creds, logins)
        streams: dict[str, dict] = {}
        for batch in _batches(logins):
            params = [("user_login", l) for l in batch] + [("first", str(BATCH))]
            for s in await self._helix(ctx, creds, "streams", params):
                if s.get("type", "live") == "live":
                    streams[s["user_login"].lower()] = s

        live, offline = [], []
        for login in logins:
            if login not in users:
                continue
            u = users[login]
            ch = TwitchChannel(login=login, name=u["name"],
                               avatar=f"/api/twitch/avatar/{login}" if u.get("avatarUrl") else None)
            s = streams.get(login)
            if s:
                ch.live = True
                ch.name = s.get("user_name") or ch.name
                ch.title = s.get("title", "")
                ch.game = s.get("game_name", "")
                ch.viewers = int(s.get("viewer_count", 0))
                ch.startedAt = dt.datetime.fromisoformat(s["started_at"].replace("Z", "+00:00")) \
                    if s.get("started_at") else None
                ch.thumbnail = f"/api/twitch/thumb/{login}"
                live.append(ch)
            else:
                offline.append(ch)
        live.sort(key=lambda c: c.viewers, reverse=True)
        return TwitchData(channels=live + offline, unknown=invalid + [l for l in logins if l not in users])
