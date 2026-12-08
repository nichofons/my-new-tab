"""FastAPI app: the API the extension's page talks to."""

from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from typing import Generic, Optional, TypeVar

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, create_model

from . import __version__
from .cache import WidgetCache
from .config import PORT, load_config
from .db import connect
from .favicons import Favicons, domain_of
from .widgets import all_widgets
from .widgets.base import WidgetContext

T = TypeVar("T")

WIDGETS = {w.id: w for w in all_widgets()}

# Hosts the server answers to. Checking Host blocks DNS-rebinding attacks from web pages.
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
# Browser origins allowed to call the API: the extension, and Vite's dev server.
DEV_ORIGINS = {"http://localhost:5199", "http://127.0.0.1:5199"}


def origin_allowed(origin: str | None) -> bool:
    return origin is None or origin.startswith("moz-extension://") or origin in DEV_ORIGINS


class WidgetEntry(BaseModel, Generic[T]):
    data: Optional[T] = None
    updatedAt: Optional[float] = None  # unix seconds of the last good fetch
    error: Optional[str] = None  # last fetch error, if the source is failing


class ServerInfo(BaseModel):
    version: str
    time: float


# One typed field per widget, so the generated TypeScript knows each widget's data shape.
WidgetEntries = create_model(
    "WidgetEntries",
    **{wid: (WidgetEntry[w.model], ...) for wid, w in WIDGETS.items()},
)


class Bootstrap(BaseModel):
    server: ServerInfo
    widgets: WidgetEntries  # type: ignore[valid-type]


@asynccontextmanager
async def lifespan(app: FastAPI):
    conn = connect()
    http = httpx.AsyncClient(timeout=10, follow_redirects=True,
                             headers={"User-Agent": f"my-new-tab/{__version__}"})
    app.state.config = load_config()
    app.state.cache = WidgetCache(conn, WidgetContext(config=app.state.config, http=http))
    app.state.favicons = Favicons(conn, http)
    yield
    await http.aclose()
    conn.close()


app = FastAPI(title="My New Tab", version=__version__, lifespan=lifespan)


@app.middleware("http")
async def guard(request: Request, call_next):
    """Only answer the extension (and the local dev server), never arbitrary web pages."""
    if request.headers.get("host") not in ALLOWED_HOSTS:
        return JSONResponse({"detail": "bad host"}, status_code=403)
    origin = request.headers.get("origin")
    if not origin_allowed(origin):
        return JSONResponse({"detail": "origin not allowed"}, status_code=403)
    if request.method == "OPTIONS":  # CORS preflight from an allowed origin
        response = JSONResponse({})
    else:
        response = await call_next(request)
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Vary"] = "Origin"
    return response


@app.get("/api/health")
async def health() -> ServerInfo:
    return ServerInfo(version=__version__, time=time.time())


@app.get("/api/bootstrap")
async def bootstrap(request: Request) -> Bootstrap:
    """Everything the page needs on load, from cache. Stale widgets refresh in the background."""
    cache: WidgetCache = request.app.state.cache
    entries = await asyncio.gather(*(cache.get(w) for w in WIDGETS.values()))
    return Bootstrap(
        server=ServerInfo(version=__version__, time=time.time()),
        widgets=WidgetEntries(**dict(zip(WIDGETS, entries))),
    )


@app.get("/api/favicon/{domain}", responses={200: {"content": {"image/*": {}}}, 404: {}})
async def favicon(domain: str, request: Request) -> Response:
    """Icon for a bookmarked site. Only domains in your bookmarks are allowed."""
    domain = domain.lower()
    allowed = {domain_of(b.url) for g in request.app.state.config.bookmarks for b in g.items}
    if domain not in allowed:
        raise HTTPException(404, "not a bookmarked domain")
    icon = await request.app.state.favicons.get(domain)
    if icon is None:
        raise HTTPException(404, "no icon")
    return Response(icon[1], media_type=icon[0], headers={
        "Cache-Control": "public, max-age=86400",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
    })


@app.get("/api/widgets/{widget_id}")
async def widget(widget_id: str, request: Request, refresh: bool = False) -> WidgetEntry:
    """One widget's data. `?refresh=true` waits for a fresh fetch."""
    w = WIDGETS.get(widget_id)
    if w is None:
        raise HTTPException(404, f"unknown widget {widget_id!r}")
    return WidgetEntry(**await request.app.state.cache.get(w, force=refresh, wait=refresh))
