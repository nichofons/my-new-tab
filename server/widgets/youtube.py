"""Live streams, upcoming streams and new uploads from your hand-picked YouTube channels.

Two lists in config.json: youtube.channels for new uploads, youtube.liveChannels for live and upcoming streams.
A channel can be in both.

Quota-cheap (PLAN.md §4.7): never search.list. Each channel's free RSS feed lists its latest videos, then one
videos.list call per 50 of them (1 unit) says which are live or upcoming. Handles are turned into channel IDs once
and cached for a week.

Without YOUTUBE_API_KEY it still works, with less: handles are resolved from the channel page, and the feeds give
new uploads, but nothing can tell live or upcoming streams apart from regular videos.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import logging
import os
import re
import sqlite3
import time
from typing import Literal, Optional

import feedparser
from html import unescape
from pydantic import BaseModel

from .base import Widget, WidgetContext

log = logging.getLogger(__name__)

API = "https://www.googleapis.com/youtube/v3"
FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={id}"
THUMB_URL = "https://i.ytimg.com/vi/{id}/mqdefault.jpg"  # 320x180
LIVE_THUMB_URL = "https://i.ytimg.com/vi/{id}/mqdefault_live.jpg"  # refreshed while live
BATCH = 50  # videos.list and channels.list take up to 50 IDs per call
CHANNELS_KEY = "youtube-channels"  # cache key for resolved channels
CHANNEL_TTL = 7 * 86400
MISSING_TTL = 3600  # a name that isn't a channel is asked about again after an hour
PER_CHANNEL = 6  # latest feed entries per channel checked for live/upcoming
MAX_RECENT = 30
UPCOMING_DAYS = 7  # scheduled further ahead than this is left out (some channels keep placeholder streams)
FEED_TIMEOUT = 15

CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
HANDLE = re.compile(r"^@[A-Za-z0-9._-]{3,30}$")
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
AVATAR_HOSTS = ("https://yt3.ggpht.com/", "https://yt3.googleusercontent.com/")

Status = Literal["live", "upcoming", "video"]


class YouTubeChannel(BaseModel):
    id: str
    name: str
    avatar: Optional[str] = None  # path on this server
    uploads: bool = False  # listed in youtube.channels: its new uploads are shown
    live: bool = False  # listed in youtube.liveChannels: its live and upcoming streams are shown


class YouTubeVideo(BaseModel):
    id: str
    title: str
    channelId: str
    channel: str  # channel name
    published: dt.datetime
    thumbnail: str  # path on this server
    status: Status = "video"
    scheduledStart: Optional[dt.datetime] = None  # upcoming streams
    startedAt: Optional[dt.datetime] = None  # live streams
    viewers: Optional[int] = None  # live streams
    duration: Optional[int] = None  # seconds; regular videos, only with an API key
    short: bool = False


class YouTubeData(BaseModel):
    live: list[YouTubeVideo]  # most viewers first
    upcoming: list[YouTubeVideo]  # soonest first
    recent: list[YouTubeVideo]  # newest first, within youtube.recentHours
    channels: list[YouTubeChannel]  # both lists, in config order (uploads list first)
    setupNeeded: bool = False  # no API key: no live or upcoming detection
    unknown: list[str] = []  # entries in config.json that aren't YouTube channels
    failed: list[str] = []  # channels whose feed couldn't be read this time


# --- config entries ------------------------------------------------------------------------------------------


def normalize(entry: str) -> Optional[str]:
    """'@Name', 'Name', a channel ID or a channel URL → '@name' or 'UC…'. None if it's none of those."""
    s = entry.strip()
    s = re.sub(r"^(https?://)?(www\.|m\.)?youtube\.com/", "", s, flags=re.I)
    s = s.split("?")[0].strip("/")
    if s.lower().startswith("channel/"):
        s = s[len("channel/"):].split("/")[0]
    else:
        s = s.split("/")[0]  # '@name/videos' → '@name'
    if CHANNEL_ID.match(s.lstrip("@")):  # an ID, also when typed like a handle ("@UC…")
        return s.lstrip("@")
    handle = s if s.startswith("@") else "@" + s
    return handle.lower() if HANDLE.match(handle) else None


def channel_entries(channels: list[str]) -> tuple[list[str], list[str]]:
    """(normalized entries in config order without repeats, invalid entries)."""
    good: list[str] = []
    bad: list[str] = []
    for raw in channels:
        key = normalize(raw)
        if key is None:
            bad.append(raw)
        elif key not in good:
            good.append(key)
    return good, bad


# --- resolved channels, cached in SQLite --------------------------------------------------------------------


def load_channels(db: sqlite3.Connection) -> dict[str, dict]:
    """{entry: {"id", "name", "avatarUrl", "at"}} or {entry: {"missing": True, "at"}}."""
    row = db.execute("SELECT value FROM cache WHERE key = ?", (CHANNELS_KEY,)).fetchone()
    return json.loads(row[0]) if row else {}


def _save_channels(db: sqlite3.Connection, channels: dict[str, dict]) -> None:
    db.execute(
        "INSERT INTO cache (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (CHANNELS_KEY, json.dumps(channels), time.time()),
    )
    db.commit()


def _fresh(info: Optional[dict], now: float) -> bool:
    if not info:
        return False
    return now - info.get("at", 0) < (MISSING_TTL if info.get("missing") else CHANNEL_TTL)


def _small_avatar(url: Optional[str]) -> Optional[str]:
    """Only YouTube's own image hosts, asked for at 88 px."""
    if not url or not url.startswith(AVATAR_HOSTS):
        return None
    return re.sub(r"=s\d+", "=s88", url, count=1)


def avatar_url(db: sqlite3.Connection, channel_id: str) -> Optional[str]:
    for info in load_channels(db).values():
        if info.get("id") == channel_id:
            return _small_avatar(info.get("avatarUrl"))
    return None


def video_ids(db: sqlite3.Connection) -> dict[str, Status]:
    """{video id: status} for the videos in the last saved widget data."""
    row = db.execute("SELECT value FROM cache WHERE key = 'youtube'").fetchone()
    if not row:
        return {}
    data = json.loads(row[0])
    return {v["id"]: v["status"] for part in ("live", "upcoming", "recent") for v in data.get(part, [])}


# --- small parsers -------------------------------------------------------------------------------------------


def parse_time(s: Optional[str]) -> Optional[dt.datetime]:
    if not s:
        return None
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def parse_duration(s: Optional[str]) -> Optional[int]:
    """ISO 8601 'PT1H2M3S' → 3723. 'P0D' (live, upcoming) → None."""
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", s or "")
    if not m:
        return None
    d, h, mi, sec = (int(x or 0) for x in m.groups())
    total = d * 86400 + h * 3600 + mi * 60 + sec
    return total or None


def parse_feed(raw: bytes) -> list[dict]:
    """A channel feed → [{"id", "title", "published", "short"}], newest first."""
    out = []
    for e in feedparser.parse(raw).entries:
        vid = e.get("yt_videoid", "")
        published = parse_time(e.get("published"))
        if not VIDEO_ID.match(vid) or published is None:
            continue
        out.append({"id": vid, "title": e.get("title", ""), "published": published,
                    "short": "/shorts/" in e.get("link", "")})
    out.sort(key=lambda v: v["published"], reverse=True)
    return out


def parse_channel_page(html: str) -> Optional[dict]:
    """The channel ID, name and avatar from a youtube.com channel page, for when there's no API key."""
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[A-Za-z0-9_-]{22})"', html)
    if not m:
        return None
    name = re.search(r'<meta property="og:title" content="([^"]*)"', html)
    image = re.search(r'<meta property="og:image" content="([^"]*)"', html)
    return {"id": m.group(1), "name": unescape(name.group(1)) if name else m.group(1),
            "avatarUrl": unescape(image.group(1)) if image else None}


def _batches(items: list[str]) -> list[list[str]]:
    return [items[i:i + BATCH] for i in range(0, len(items), BATCH)]


class YouTubeAuthError(RuntimeError):
    pass


class YouTubeWidget(Widget):
    id = "youtube"
    ttl = 300  # 5 minutes: about 1 quota unit each time, far under the 10,000 a day
    model = YouTubeData
    privacy = "public"

    def redact(self, data: YouTubeData) -> YouTubeData:
        return data  # nothing personal; only used if config.json sets youtube to "redact"

    # --- API ----------------------------------------------------------------------------------------------

    async def _api(self, ctx: WidgetContext, key: str, path: str, params: dict) -> list[dict]:
        r = await ctx.http.get(f"{API}/{path}", params={**params, "key": key})
        if r.status_code in (400, 403):
            try:
                reason = r.json()["error"]["errors"][0]["reason"]
            except Exception:
                reason = ""
            if reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
                raise YouTubeAuthError("YouTube API quota used up for today")
            if reason in ("accessNotConfigured", "SERVICE_DISABLED"):
                raise YouTubeAuthError("Turn on YouTube Data API v3 for this key's Google Cloud project")
            if reason == "keyInvalid" or "API key not valid" in r.text:
                raise YouTubeAuthError("YouTube didn't accept YOUTUBE_API_KEY")
        r.raise_for_status()
        return r.json().get("items", [])

    async def _resolve_with_key(self, ctx: WidgetContext, key: str, entries: list[str]) -> dict[str, dict]:
        found: dict[str, dict] = {}

        def info(item: dict) -> dict:
            sn = item.get("snippet", {})
            thumbs = sn.get("thumbnails", {})
            pic = (thumbs.get("default") or thumbs.get("medium") or {}).get("url")
            return {"id": item["id"], "name": sn.get("title") or item["id"], "avatarUrl": pic}

        ids = [e for e in entries if not e.startswith("@")]
        for batch in _batches(ids):
            for item in await self._api(ctx, key, "channels", {"part": "snippet", "id": ",".join(batch)}):
                found[item["id"]] = info(item)
        for handle in (e for e in entries if e.startswith("@")):
            items = await self._api(ctx, key, "channels", {"part": "snippet", "forHandle": handle})
            if items:
                found[handle] = info(items[0])
        return found

    async def _resolve_from_page(self, ctx: WidgetContext, entries: list[str]) -> dict[str, dict]:
        found: dict[str, dict] = {}
        for entry in entries:
            path = entry if entry.startswith("@") else f"channel/{entry}"
            r = await ctx.http.get(f"https://www.youtube.com/{path}", timeout=FEED_TIMEOUT,
                                   follow_redirects=True, headers={"Accept-Language": "en"})
            if r.status_code == 404:
                continue
            r.raise_for_status()
            page = parse_channel_page(r.text)
            if page:
                found[entry] = page
        return found

    async def _channels(self, ctx: WidgetContext, key: Optional[str], entries: list[str]) -> dict[str, dict]:
        cached = load_channels(ctx.db)
        now = time.time()
        stale = [e for e in entries if not _fresh(cached.get(e), now)]
        if stale:
            try:
                found = await (self._resolve_with_key(ctx, key, stale) if key
                               else self._resolve_from_page(ctx, stale))
            except YouTubeAuthError:
                raise
            except Exception as exc:  # keep what we knew; try again next time
                log.warning("youtube channel lookup failed: %s", exc)
            else:
                for e in stale:
                    cached[e] = {**found[e], "at": now} if e in found else {"missing": True, "at": now}
                _save_channels(ctx.db, {e: cached[e] for e in entries if e in cached})
        return cached

    async def _feed(self, ctx: WidgetContext, channel_id: str) -> list[dict]:
        r = await ctx.http.get(FEED_URL.format(id=channel_id), timeout=FEED_TIMEOUT)
        r.raise_for_status()
        return parse_feed(r.content)

    # --- fetch --------------------------------------------------------------------------------------------

    async def fetch(self, ctx: WidgetContext) -> YouTubeData:
        cfg = ctx.config.youtube
        upload_entries, _ = channel_entries(cfg.channels)
        live_entries, _ = channel_entries(cfg.liveChannels)
        entries, invalid = channel_entries(cfg.channels + cfg.liveChannels)
        key = os.environ.get("YOUTUBE_API_KEY", "").strip() or None
        if not entries:
            return YouTubeData(live=[], upcoming=[], recent=[], channels=[], setupNeeded=key is None,
                               unknown=invalid)

        known = await self._channels(ctx, key, entries)
        channels: list[YouTubeChannel] = []
        unknown = list(invalid)
        for e in entries:
            info = known.get(e)
            if not info or info.get("missing"):
                if info:  # looked up and not found (a failed lookup just waits for next time)
                    unknown.append(e)
                continue
            same = next((c for c in channels if c.id == info["id"]), None)
            if same is None:
                same = YouTubeChannel(
                    id=info["id"], name=info["name"],
                    avatar=f"/api/youtube/avatar/{info['id']}" if _small_avatar(info.get("avatarUrl")) else None)
                channels.append(same)
            # The same channel can be in both lists, or listed by handle and by ID.
            same.uploads = same.uploads or e in upload_entries
            same.live = same.live or e in live_entries
        if not channels:
            return YouTubeData(live=[], upcoming=[], recent=[], channels=[], setupNeeded=key is None,
                               unknown=unknown)

        results = await asyncio.gather(*(self._feed(ctx, c.id) for c in channels), return_exceptions=True)
        failed = []
        feeds: dict[str, list[dict]] = {}
        for c, res in zip(channels, results):
            if isinstance(res, BaseException):
                log.info("youtube feed for %s failed: %s", c.name, res)
                failed.append(c.name)
            else:
                feeds[c.id] = res
        if not feeds:
            raise RuntimeError("Couldn't read any YouTube channel feeds")

        now = dt.datetime.now(dt.timezone.utc)
        since = now - dt.timedelta(hours=cfg.recentHours)
        names = {c.id: c.name for c in channels}
        uploads = {c.id for c in channels if c.uploads}
        streams = {c.id for c in channels if c.live}
        candidates: dict[str, YouTubeVideo] = {}
        for cid, items in feeds.items():
            items = [v for v in items if cfg.shorts or not v["short"]]
            # Live channels: the latest few, where live and upcoming streams show up. Upload channels: what's recent.
            for i, v in enumerate(items):
                if (cid in streams and i < PER_CHANNEL) or (cid in uploads and v["published"] >= since):
                    candidates[v["id"]] = YouTubeVideo(
                        id=v["id"], title=v["title"], channelId=cid, channel=names[cid],
                        published=v["published"], thumbnail=f"/api/youtube/thumb/{v['id']}", short=v["short"])

        if key:
            await self._add_details(ctx, key, candidates)

        live, upcoming, recent = [], [], []
        soon_limit = now + dt.timedelta(days=UPCOMING_DAYS)
        for v in candidates.values():
            if v.status in ("live", "upcoming") and v.channelId not in streams:
                continue  # an upload channel's stream; it shows up as an upload once it's over
            if v.status == "live":
                live.append(v)
            elif v.status == "upcoming":
                # Late streams still count as upcoming for a day; far-off placeholders are left out.
                if v.scheduledStart and now - dt.timedelta(days=1) <= v.scheduledStart <= soon_limit:
                    upcoming.append(v)
            elif v.channelId in uploads and v.published >= since:
                recent.append(v)
        live.sort(key=lambda v: v.viewers or 0, reverse=True)
        upcoming.sort(key=lambda v: v.scheduledStart)  # type: ignore[arg-type, return-value]
        recent.sort(key=lambda v: v.published, reverse=True)
        return YouTubeData(live=live, upcoming=upcoming, recent=recent[:MAX_RECENT], channels=channels,
                           setupNeeded=key is None, unknown=unknown, failed=failed)

    async def _add_details(self, ctx: WidgetContext, key: str, videos: dict[str, YouTubeVideo]) -> None:
        """Live/upcoming status, start times, viewers and durations, from videos.list. Drops deleted videos."""
        seen: set[str] = set()
        for batch in _batches(list(videos)):
            items = await self._api(ctx, key, "videos", {
                "part": "snippet,liveStreamingDetails,contentDetails", "id": ",".join(batch), "maxResults": BATCH})
            for item in items:
                v = videos.get(item.get("id", ""))
                if v is None:
                    continue
                seen.add(v.id)
                sn = item.get("snippet", {})
                lsd = item.get("liveStreamingDetails") or {}
                v.title = sn.get("title") or v.title
                state = sn.get("liveBroadcastContent", "none")
                if state == "live":
                    v.status = "live"
                    v.startedAt = parse_time(lsd.get("actualStartTime"))
                    v.viewers = int(lsd["concurrentViewers"]) if str(lsd.get("concurrentViewers", "")).isdigit() \
                        else None
                elif state == "upcoming":
                    v.status = "upcoming"
                    v.scheduledStart = parse_time(lsd.get("scheduledStartTime"))
                else:
                    v.duration = parse_duration(item.get("contentDetails", {}).get("duration"))
                    # A finished stream counts from when it went live, not when it was scheduled.
                    started = parse_time(lsd.get("actualStartTime"))
                    if started:
                        v.published = started
        for vid in [vid for vid in videos if vid not in seen]:
            del videos[vid]  # private, deleted or not out yet
