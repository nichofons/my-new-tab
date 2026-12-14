"""News from RSS and Atom feeds, grouped into tabs from config.json.

Feeds are fetched in parallel, each with its own timeout. Each feed's last good result is kept in the
cache table, so one slow or broken site never empties its tab: its stories stay until it's back.
Thumbnails are served through the local server (/api/news/image/<id>), because the extension page
may only load images from it, and so the news sites don't see every new tab you open.
A story whose feed has no image (NHK, Hacker News) gets its article page's og:image, looked up once per story.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import html
import json
import logging
import re
import sqlite3
import time
from calendar import timegm
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import feedparser
from pydantic import BaseModel

from ..config import NewsFeed
from .base import Widget, WidgetContext

log = logging.getLogger(__name__)

FEED_TIMEOUT = 15  # seconds per feed; they are fetched in parallel, so a slow one holds up nothing
PER_FEED = 40  # stories kept from each feed
SUMMARY_CHARS = 240
FEED_KEY = "news-feed:"  # cache key prefix for each feed's last good stories
PAGE_TIMEOUT = 6  # seconds per article page, when looking for its og:image
PAGE_BYTES = 400_000  # og:image is in the <head>; stop reading after this much
PAGE_LOOKUPS = 15  # article pages read per feed per fetch, newest stories first
PAGE_PARALLEL = 4
NO_PAGE_LOOKUP = ("news.google.com",)  # redirect pages that rate-limit; nothing to find there
# Article pages are asked for like a browser would: some sites answer anything else with an empty page or a 403.
PAGE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0",
    "Accept": "text/html,application/xhtml+xml",
}

READ_SCHEMA = """
CREATE TABLE IF NOT EXISTS news_read (
    id      TEXT PRIMARY KEY,
    read_at REAL NOT NULL
);
"""
READ_KEEP_DAYS = 90


class Story(BaseModel):
    id: str
    title: str
    url: str
    source: str
    published: Optional[dt.datetime] = None
    summary: str = ""
    image: Optional[str] = None  # path on this server, e.g. /api/news/image/<id>
    read: bool = False


class NewsTabData(BaseModel):
    name: str
    stories: list[Story]


class NewsData(BaseModel):
    tabs: list[NewsTabData]
    failing: list[str] = []  # feeds that couldn't be fetched just now (showing their last stories)


# ---- parsing ----


class _Text(HTMLParser):
    """HTML → plain text, and the first image's src."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.img: Optional[str] = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if tag == "img" and self.img is None:
            self.img = dict(attrs).get("src")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def _text_and_image(fragment: str) -> tuple[str, Optional[str]]:
    p = _Text()
    try:
        p.feed(fragment)
        p.close()
    except Exception:  # malformed HTML: keep what was read
        pass
    return re.sub(r"\s+", " ", "".join(p.parts)).strip(), p.img


_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r'([a-zA-Z:_-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')')


def page_image(page: str, base: str) -> Optional[str]:
    """The og:image (or twitter:image) of an article page, as an absolute http(s) URL."""
    found: dict[str, str] = {}
    for tag in _META.findall(page):
        attrs = {k.lower(): html.unescape(a or b) for k, a, b in _ATTR.findall(tag)}
        name = (attrs.get("property") or attrs.get("name") or "").lower()
        if name in ("og:image", "og:image:url", "og:image:secure_url", "twitter:image") and attrs.get("content"):
            found.setdefault(name, attrs["content"].strip())
    for name in ("og:image:secure_url", "og:image", "og:image:url", "twitter:image"):
        if name in found:
            url = urljoin(base, found[name])
            return url if url.startswith(("http://", "https://")) else None
    return None


def _shorten(text: str, limit: int = SUMMARY_CHARS) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",.;:-–—")
    return cut + "…"


def story_id(key: str) -> str:
    return hashlib.sha1(key.encode()).hexdigest()[:16]


def thumbnail(url: str) -> str:
    """Ask the image CDNs we know for a card-sized copy instead of the full-size original."""
    parts = urlsplit(url)
    host = parts.netloc
    if host.endswith("futurecdn.net"):  # PC Gamer: name-1920-80.jpg → name-480-80.jpg
        return re.sub(r"-\d{3,4}-(\d+)\.(jpe?g|png|webp)$", r"-480-\1.\2", url)
    if host.endswith("gnwcdn.com") or host.endswith("compote.slate.com"):  # RPS, Slate
        q = dict(parse_qsl(parts.query))
        q["width"] = "480"
        return urlunsplit(parts._replace(query=urlencode(q)))
    return url


def _entry_image(e: feedparser.FeedParserDict, html_img: Optional[str]) -> Optional[str]:
    for t in e.get("media_thumbnail") or []:
        if t.get("url"):
            return t["url"]
    for m in e.get("media_content") or []:
        if m.get("url") and (m.get("medium") == "image" or str(m.get("type", "")).startswith("image/")):
            return m["url"]
    for enc in e.get("enclosures") or []:
        if str(enc.get("type", "")).startswith("image/") and enc.get("href"):
            return enc["href"]
    return html_img


def parse_feed(raw: bytes, source: str) -> list[dict]:
    """Stories from one feed as plain dicts (kept in the cache), newest first, with full image URLs."""
    d = feedparser.parse(raw)
    if not d.entries and not d.get("version"):  # e.g. an HTML error page; an empty feed is fine
        raise ValueError("not an RSS or Atom feed")
    stories = []
    for e in d.entries:
        link = e.get("link")
        title = html.unescape(e.get("title", "")).strip()
        if not link or not title or not link.startswith(("http://", "https://")):
            continue
        body = e.get("summary") or (e["content"][0].get("value", "") if e.get("content") else "")
        text, html_img = _text_and_image(body)
        when = e.get("published_parsed") or e.get("updated_parsed")
        image = _entry_image(e, html_img)
        stories.append({
            "id": story_id(e.get("id") or link),
            "title": title,
            "url": link,
            "source": source,
            "published": timegm(when) if when else None,
            "summary": _shorten(text),
            "imageUrl": thumbnail(image) if image and image.startswith(("http://", "https://")) else None,
        })
    stories.sort(key=lambda s: s["published"] or 0, reverse=True)
    return stories[:PER_FEED]


def _same_story_key(s: dict) -> tuple[str, str]:
    u = urlsplit(s["url"])
    return (u.netloc.removeprefix("www.") + u.path.rstrip("/")).lower(), s["title"].lower()


def merge(feeds: list[list[dict]], *, limit: int, max_age_days: int, now: float) -> list[dict]:
    """One tab's stories: newest first, duplicates (same link or same headline) dropped, old ones cut."""
    oldest = now - max_age_days * 86400
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    out = []
    for s in sorted((s for f in feeds for s in f), key=lambda s: s["published"] or 0, reverse=True):
        if s["published"] and s["published"] < oldest:
            continue
        url_key, title_key = _same_story_key(s)
        if url_key in seen_urls or title_key in seen_titles:
            continue
        seen_urls.add(url_key)
        seen_titles.add(title_key)
        out.append(s)
    return out[:limit]


def _to_story(s: dict) -> Story:
    published = dt.datetime.fromtimestamp(s["published"], dt.timezone.utc) if s["published"] else None
    image = f"/api/news/image/{s['id']}" if s.get("imageUrl") else None
    return Story(id=s["id"], title=s["title"], url=s["url"], source=s["source"], published=published,
                 summary=s["summary"], image=image)


# ---- per-feed cache ----


def _load_feed(db: sqlite3.Connection, url: str) -> Optional[list[dict]]:
    row = db.execute("SELECT value FROM cache WHERE key = ?", (FEED_KEY + url,)).fetchone()
    return json.loads(row[0]) if row else None


def _save_feed(db: sqlite3.Connection, url: str, stories: list[dict]) -> None:
    db.execute(
        "INSERT INTO cache (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (FEED_KEY + url, json.dumps(stories), time.time()),
    )
    db.commit()


_image_index: dict[str, tuple[float, dict[str, str]]] = {}


def image_url(db: sqlite3.Connection, sid: str) -> Optional[str]:
    """The original image URL of a story we fetched. Only these are ever proxied."""
    for key, value, updated in db.execute(
        "SELECT key, value, updated_at FROM cache WHERE key LIKE ?", (FEED_KEY + "%",)
    ):
        hit = _image_index.get(key)
        if hit is None or hit[0] != updated:
            hit = (updated, {s["id"]: s["imageUrl"] for s in json.loads(value) if s.get("imageUrl")})
            _image_index[key] = hit
        if sid in hit[1]:
            return hit[1][sid]
    return None


# ---- read state ----


def ensure_read_table(db: sqlite3.Connection) -> None:
    db.executescript(READ_SCHEMA)


def mark_read(db: sqlite3.Connection, ids: list[str], read: bool = True) -> None:
    ensure_read_table(db)
    if read:
        now = time.time()
        db.executemany("INSERT OR REPLACE INTO news_read (id, read_at) VALUES (?, ?)", [(i, now) for i in ids])
    else:
        db.executemany("DELETE FROM news_read WHERE id = ?", [(i,) for i in ids])
    db.commit()


def read_ids(db: sqlite3.Connection) -> set[str]:
    ensure_read_table(db)
    return {r[0] for r in db.execute("SELECT id FROM news_read")}


class NewsWidget(Widget):
    id = "news"
    ttl = 900  # 15 minutes
    model = NewsData
    privacy = "public"

    def redact(self, data: NewsData) -> NewsData:
        return data  # nothing personal; only used if config.json sets news to "redact"

    def annotate(self, data: dict, ctx: WidgetContext) -> dict:
        """Read state changes between fetches, so it's added on every read rather than cached."""
        read = read_ids(ctx.db)
        return {**data, "tabs": [
            {**tab, "stories": [{**s, "read": s["id"] in read} for s in tab["stories"]]}
            for tab in data["tabs"]
        ]}

    async def _fetch_feed(self, ctx: WidgetContext, feed: NewsFeed) -> tuple[list[dict], bool]:
        """(stories, ok). On failure, the feed's last good stories and ok=False."""
        try:
            r = await ctx.http.get(feed.url, timeout=FEED_TIMEOUT)
            r.raise_for_status()
            stories = parse_feed(r.content, feed.name)
            await self._page_images(ctx, stories, _load_feed(ctx.db, feed.url) or [])
            _save_feed(ctx.db, feed.url, stories)
            return stories, True
        except Exception as exc:
            log.warning("news feed %s failed: %r", feed.name, exc)
            return _load_feed(ctx.db, feed.url) or [], False

    async def _page_images(self, ctx: WidgetContext, stories: list[dict], before: list[dict]) -> None:
        """Images for stories their feed gave none, from each article's og:image. A story is looked up once:
        the answer (an image or none) is kept with it in the feed's cache."""
        known = {s["id"]: s for s in before if s.get("pageChecked")}
        todo = []
        for s in stories:
            if s["imageUrl"]:
                continue
            if s["id"] in known:
                s["imageUrl"], s["pageChecked"] = known[s["id"]].get("imageUrl"), True
            elif urlsplit(s["url"]).netloc.lower() not in NO_PAGE_LOOKUP:
                todo.append(s)
        gate = asyncio.Semaphore(PAGE_PARALLEL)

        async def look(s: dict) -> None:
            async with gate:
                try:
                    async with ctx.http.stream("GET", s["url"], timeout=PAGE_TIMEOUT, follow_redirects=True,
                                               headers=PAGE_HEADERS) as r:
                        if r.status_code != 200 and r.status_code < 400 or r.status_code == 429 \
                                or r.status_code >= 500:
                            return  # 202 "come back later", rate limits, outages: try again next time
                        page = b""
                        async for chunk in r.aiter_bytes():
                            page += chunk
                            if len(page) >= PAGE_BYTES:
                                break
                        found = None
                        if r.is_success and "html" in r.headers.get("content-type", "html"):
                            found = page_image(page.decode(r.encoding or "utf-8", "replace"), str(r.url))
                except Exception as exc:  # unreachable: try again next time
                    log.info("og:image for %s failed: %s", s["url"], exc)
                    return
                s["imageUrl"], s["pageChecked"] = (thumbnail(found) if found else None), True

        await asyncio.gather(*(look(s) for s in todo[:PAGE_LOOKUPS]))

    async def fetch(self, ctx: WidgetContext) -> NewsData:
        cfg = ctx.config.news
        feeds = {f.url: f for tab in cfg.tabs for f in tab.feeds}  # a feed in two tabs is fetched once
        results = dict(zip(feeds, await asyncio.gather(*(self._fetch_feed(ctx, f) for f in feeds.values()))))
        if feeds and not any(ok for _, ok in results.values()):
            raise RuntimeError("no news feed could be reached")  # keeps the last good result

        now = time.time()
        with ctx.db:  # forget read marks for stories long gone
            ensure_read_table(ctx.db)
            ctx.db.execute("DELETE FROM news_read WHERE read_at < ?", (now - READ_KEEP_DAYS * 86400,))
        tabs = [
            NewsTabData(name=tab.name, stories=[
                _to_story(s) for s in merge([results[f.url][0] for f in tab.feeds],
                                            limit=cfg.maxPerTab, max_age_days=cfg.maxAgeDays, now=now)
            ])
            for tab in cfg.tabs
        ]
        failing = [feeds[u].name for u, (_, ok) in results.items() if not ok]
        return NewsData(tabs=tabs, failing=failing)
