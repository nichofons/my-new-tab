"""FastAPI app: the API the extension's page talks to."""

from __future__ import annotations

import asyncio
import json
import time
from contextlib import asynccontextmanager
from typing import Generic, Optional, TypeVar

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, create_model

from . import __version__
from . import clients
from . import layout as layouts_store
from .layout import Layouts
from .cache import WidgetCache
from .config import PORT, ROOT, PrivacyLevel, SearchConfig, load_config, obs_password
from .db import connect
from .events import EventBus
from .favicons import Favicons, domain_of
from .obs import start_watcher, stop_watcher
from .privacy import ManualMode, PrivacyInfo, PrivacyState, profile_of
from .routes_anki import router as anki_router
from .routes_layout import router as layout_router
from .routes_news import router as news_router
from .routes_settings import router as settings_router
from .routes_tasks import router as tasks_router
from .routes_twitch import router as twitch_router
from .routes_youtube import router as youtube_router
from .tasks import TaskStore
from .widgets import all_widgets
from .widgets.base import Widget, WidgetContext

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
    privacy: PrivacyLevel = "hide"  # this widget's level in privacy mode
    hidden: bool = False  # True when privacy mode withheld the data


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
    privacy: PrivacyInfo
    widgets: WidgetEntries  # type: ignore[valid-type]
    layout: Layouts = {}  # saved card arrangements, by column count
    search: SearchConfig = SearchConfig()  # the search bar's engine and your own !bangs


class ManualRequest(BaseModel):
    mode: ManualMode


def apply_privacy(widget: Widget, entry: dict, state: PrivacyState, active: bool) -> WidgetEntry:
    """Shape one cached entry for the page. In privacy mode, personal data never leaves the server."""
    level = state.level_for(widget.id, widget.privacy)
    out = WidgetEntry(**entry, privacy=level)
    if not active or level == "public":
        return out
    if level == "redact" and out.data is not None:
        redacted = widget.redact(widget.model.model_validate(out.data))
        if redacted is not None:
            return out.model_copy(update={"data": redacted.model_dump(mode="json")})
    # "hide", or a redact that removed everything: send nothing, not even the error text.
    return WidgetEntry(privacy=level, hidden=True, updatedAt=out.updatedAt)


@asynccontextmanager
async def lifespan(app: FastAPI):
    conn = connect()
    http = httpx.AsyncClient(timeout=10, follow_redirects=True,
                             headers={"User-Agent": f"my-new-tab/{__version__}"})
    app.state.config = load_config()
    app.state.cache = WidgetCache(conn, WidgetContext(config=app.state.config, http=http, db=conn))
    app.state.favicons = Favicons(conn, http)
    app.state.bus = EventBus()
    app.state.privacy = PrivacyState(conn, app.state.config.privacy, app.state.bus)
    app.state.tasks = TaskStore(conn)
    app.state.widgets = WIDGETS
    app.state.background = set()  # keeps background tasks referenced until they finish
    app.state.obs_task = start_watcher(app.state.privacy, app.state.config.privacy.obs, obs_password())
    yield
    await stop_watcher(app.state.obs_task)
    await http.aclose()
    conn.close()


app = FastAPI(title="My New Tab", version=__version__, lifespan=lifespan)
app.include_router(tasks_router)
app.include_router(news_router)
app.include_router(twitch_router)
app.include_router(youtube_router)
app.include_router(anki_router)
app.include_router(layout_router)
app.include_router(settings_router)


@app.middleware("http")
async def guard(request: Request, call_next):
    """Answer the extension (and the local dev server), and LAN clients with a token. Never arbitrary web pages."""
    origin = request.headers.get("origin")
    if request.headers.get("host") in ALLOWED_HOSTS:
        if not origin_allowed(origin):
            return JSONResponse({"detail": "origin not allowed"}, status_code=403)
        methods, headers = "GET, POST, PUT, PATCH, DELETE", "Content-Type, X-Profile"
    else:
        # Another device, or a page using this PC's network address. Only with "lan" on, and only with a client's token.
        # The token also defeats DNS rebinding: a web page can pick the Host but can't know a token.
        if not request.app.state.config.lan.enabled:
            return JSONResponse({"detail": "bad host"}, status_code=403)
        if origin == f"http://{request.headers.get('host')}":
            origin = None  # the tablet pages loading their files or calling home: same origin, no CORS needed
        if clients.is_page(request.method, request.url.path) and not origin:
            return await call_next(request)
        if request.method == "OPTIONS" and origin and clients.any_origin(origin):
            response = JSONResponse({})  # preflight: browsers send it without the token
            _cors(response, origin, "GET", "Authorization")
            return response
        client = clients.find(clients.token_of(request))
        if client is None:
            return JSONResponse({"detail": "token required"}, status_code=401)
        if origin and origin not in client.origins:
            return JSONResponse({"detail": "origin not allowed"}, status_code=403)
        if not clients.allowed(client, request.method, request.url.path):
            return JSONResponse({"detail": "not allowed for this client"}, status_code=403)
        request.state.client = client
        methods, headers = "GET", "Authorization"
    if request.method == "OPTIONS":  # CORS preflight from an allowed origin
        response = JSONResponse({})
    else:
        response = await call_next(request)
    if origin:
        _cors(response, origin, methods, headers)
    return response


def _cors(response: Response, origin: str, methods: str, headers: str) -> None:
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Access-Control-Allow-Methods"] = methods
    response.headers["Access-Control-Allow-Headers"] = headers
    response.headers["Vary"] = "Origin"


TABLET_DIST = ROOT / "tablet" / "dist"  # npm run build:tablet


@app.get("/tp/assets/{name}", include_in_schema=False)
async def tablet_asset(name: str) -> FileResponse:
    path = TABLET_DIST / "assets" / name
    if "/" in name or "\\" in name or name.startswith(".") or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/tp/{view}", include_in_schema=False)
async def tablet_page(view: str) -> FileResponse:
    """A tile for a Touch Portal web view: /tp/live, /tp/schedule, /tp/weather, /tp/clock (add ?token=)."""
    page = TABLET_DIST / "tablet.html"
    if not page.is_file():
        raise HTTPException(404, "tablet pages not built: npm run build:tablet")
    return FileResponse(page, headers={"Cache-Control": "no-cache"})


@app.get("/api/health")
async def health() -> ServerInfo:
    return ServerInfo(version=__version__, time=time.time())


@app.get("/api/bootstrap")
async def bootstrap(request: Request) -> Bootstrap:
    """Everything the page needs on load, from cache. Stale widgets refresh in the background."""
    cache: WidgetCache = request.app.state.cache
    state: PrivacyState = request.app.state.privacy
    info = state.info(profile_of(request))
    entries = await asyncio.gather(*(cache.get(w) for w in WIDGETS.values()))
    shown = {w.id: apply_privacy(w, e, state, info.active) for w, e in zip(WIDGETS.values(), entries)}
    groups = None
    if info.active:  # only name the bookmark groups the page is allowed to show
        marks = shown["bookmarks"]
        groups = {g["name"] for g in marks.data["groups"]} if marks.data and not marks.hidden else set()
    return Bootstrap(
        server=ServerInfo(version=__version__, time=time.time()),
        privacy=info,
        widgets=WidgetEntries(**shown),
        layout=layouts_store.visible(layouts_store.load(cache.ctx.db), groups),
        search=request.app.state.config.search,
    )


class ClientBootstrap(BaseModel):
    client: str
    privacy: PrivacyInfo
    widgets: dict[str, WidgetEntry]  # only the widgets this client may read


@app.get("/api/client", responses={404: {}})
async def client_bootstrap(request: Request) -> ClientBootstrap:
    """A LAN client's own view: its name, privacy state and every widget it may read, in one call."""
    client: clients.Client | None = getattr(request.state, "client", None)
    if client is None:
        raise HTTPException(404, "only for LAN clients")
    cache: WidgetCache = request.app.state.cache
    state: PrivacyState = request.app.state.privacy
    info = state.info(profile_of(request))
    mine = [w for w in WIDGETS.values() if clients.client_can_read(client, w.id)]
    entries = await asyncio.gather(*(cache.get(w) for w in mine))
    return ClientBootstrap(client=client.name, privacy=info,
                           widgets={w.id: apply_privacy(w, e, state, info.active) for w, e in zip(mine, entries)})


@app.get("/api/privacy")
async def get_privacy(request: Request) -> PrivacyInfo:
    return request.app.state.privacy.info(profile_of(request))


@app.post("/api/privacy")
async def set_privacy(body: ManualRequest, request: Request) -> PrivacyInfo:
    """Manual override: "on" forces privacy mode, "off" forces it off, "auto" follows OBS."""
    state: PrivacyState = request.app.state.privacy
    state.set_manual(body.mode)
    return state.info(profile_of(request))


@app.get("/api/events", response_class=StreamingResponse,
         responses={200: {"content": {"text/event-stream": {}}}})
async def events(request: Request) -> StreamingResponse:
    """Server-Sent Events, so open tabs react instantly.

    `privacy`: the full privacy state as this page's profile mode sees it (?profile=), on connect and whenever it
    changes.
    `tasks`: tasks changed in some tab; carries no task data, the page refetches.
    `config`: settings were saved and widgets refetched; the page reloads its data.
    `layout`: the card layout was saved in some tab; the page reloads it.
    """
    state: PrivacyState = request.app.state.privacy
    bus: EventBus = request.app.state.bus
    profile = profile_of(request)
    queue = bus.subscribe()

    async def stream():
        try:
            yield sse("privacy", state.info(profile))
            while not await request.is_disconnected():
                try:
                    event, payload = await asyncio.wait_for(queue.get(), timeout=15)
                    yield sse(event, state.info(profile) if event == "privacy" else payload)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"  # comment line; stops proxies and timeouts closing it
        finally:
            bus.unsubscribe(queue)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store"})


def sse(event: str, payload: BaseModel | dict) -> str:
    data = payload.model_dump_json() if isinstance(payload, BaseModel) else json.dumps(payload)
    return f"event: {event}\ndata: {data}\n\n"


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
    entry = await request.app.state.cache.get(w, force=refresh, wait=refresh)
    return apply_privacy(w, entry, request.app.state.privacy, request.app.state.privacy.active_for(request))
