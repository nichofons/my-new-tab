"""Fetches and caches site icons for bookmark tiles.

The server does this (rather than a third-party icon service) so your bookmark list isn't sent anywhere.
Only domains that appear in your bookmarks can be fetched, so this can't be used as an open proxy.
"""

from __future__ import annotations

import logging
import sqlite3
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx

log = logging.getLogger(__name__)

TTL = 7 * 24 * 3600  # refetch icons weekly
MISS_TTL = 24 * 3600  # retry sites with no icon found daily
MAX_BYTES = 256 * 1024
IMAGE_TYPES = ("image/png", "image/x-icon", "image/vnd.microsoft.icon", "image/svg+xml",
               "image/jpeg", "image/gif", "image/webp")

SCHEMA = """
CREATE TABLE IF NOT EXISTS favicons (
    domain       TEXT PRIMARY KEY,
    content_type TEXT,             -- NULL when no icon could be found
    data         BLOB,
    fetched_at   REAL NOT NULL
);
"""


def domain_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


class _IconLinks(HTMLParser):
    """Collects <link rel="icon" ...> hrefs, preferring larger declared sizes."""

    def __init__(self) -> None:
        super().__init__()
        self.found: list[tuple[int, str]] = []

    def handle_starttag(self, tag, attrs):
        if tag != "link":
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        rels = a.get("rel", "").lower().split()
        if a.get("href") and ("icon" in rels or "apple-touch-icon" in rels):
            size = 0
            for s in a.get("sizes", "").split():
                w = s.lower().split("x")[0]
                size = max(size, int(w) if w.isdigit() else 0)
            if "apple-touch-icon" in rels:
                size = max(size, 180)
            self.found.append((size, a["href"]))


def icon_candidates(page_url: str, html: str) -> list[str]:
    """Icon URLs to try, best first: declared icons (largest first, capped near 64 px), then /favicon.ico."""
    parser = _IconLinks()
    try:
        parser.feed(html)
    except Exception:
        pass
    # Prefer icons around 32–192 px: sharp on the tile without downloading huge images.
    ranked = sorted(parser.found, key=lambda p: (p[0] > 192, -min(p[0], 192)))
    urls = [urljoin(page_url, href) for _, href in ranked]
    urls.append(urljoin(page_url, "/favicon.ico"))
    return list(dict.fromkeys(u for u in urls if u.startswith(("http://", "https://"))))


class Favicons:
    def __init__(self, conn: sqlite3.Connection, http: httpx.AsyncClient):
        self.conn = conn
        self.http = http
        conn.executescript(SCHEMA)

    async def get(self, domain: str) -> tuple[str, bytes] | None:
        row = self.conn.execute(
            "SELECT content_type, data, fetched_at FROM favicons WHERE domain = ?", (domain,)
        ).fetchone()
        if row and time.time() - row[2] < (TTL if row[0] else MISS_TTL):
            return (row[0], row[1]) if row[0] else None
        icon = await self._fetch(domain)
        if icon is None and row and row[0]:
            return row[0], row[1]  # keep the old icon if the site is down right now
        self.conn.execute(
            "INSERT OR REPLACE INTO favicons (domain, content_type, data, fetched_at) VALUES (?, ?, ?, ?)",
            (domain, icon[0] if icon else None, icon[1] if icon else None, time.time()),
        )
        self.conn.commit()
        return icon

    async def _fetch(self, domain: str) -> tuple[str, bytes] | None:
        page_url = f"https://{domain}/"
        try:
            page = await self.http.get(page_url)
            html = ""
            if "html" in page.headers.get("content-type", ""):
                # Icon links live in <head>, which on some sites comes after a megabyte of inline CSS.
                text = page.text
                end = text.find("</head>")
                html = text[:end] if end > 0 else text[:2_000_000]
            page_url = str(page.url)
        except httpx.HTTPError:
            html = ""
        for url in icon_candidates(page_url, html):
            try:
                r = await self.http.get(url)
            except httpx.HTTPError:
                continue
            ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
            if r.status_code == 200 and ctype in IMAGE_TYPES and 0 < len(r.content) <= MAX_BYTES:
                return ctype, r.content
        log.info("no favicon found for %s", domain)
        return None
