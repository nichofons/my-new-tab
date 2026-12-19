"""The settings page's API: edit config.json and set secrets, applied without restarting the server.

Secrets are write-only: the page learns whether each one is set, never its value.
Like tasks, settings are locked (423) while privacy mode is on: the page would show your bookmarks,
channels and where you live, and typing a secret on stream is never a good idea.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .config import (SECRETS, Config, PrivacyLevel, check_secret, config_path, obs_password, save_config,
                     secret_is_set, set_secret)
from .obs import start_watcher, stop_watcher
from .widgets.calendar import SECRET as CALENDAR_SECRET, calendar_urls, is_calendar_url

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/settings", tags=["settings"])

GEOCODE_API = "https://geocoding-api.open-meteo.com/v1/search"


class SecretInfo(BaseModel):
    key: str
    label: str
    group: str
    help: str
    url: Optional[str] = None
    set: bool


class WidgetInfo(BaseModel):
    id: str
    privacy: PrivacyLevel  # the widget's own level in privacy mode, used unless config overrides it


class Settings(BaseModel):
    config: Config
    file: str  # "config.json", or "config.example.json" until the first save
    secrets: list[SecretInfo]
    widgets: list[WidgetInfo]


class SecretsUpdate(BaseModel):
    #: New values by key. An empty string clears that secret; keys left out are unchanged.
    values: dict[str, str] = Field(min_length=1)


class Place(BaseModel):
    name: str
    region: str  # e.g. "Washington, United States"
    latitude: float
    longitude: float
    timezone: str


def unlocked(request: Request) -> None:
    if request.app.state.privacy.active_for(request):
        raise HTTPException(423, "Settings are hidden while privacy mode is on")


def current(app: FastAPI) -> Settings:
    return Settings(
        config=app.state.config,
        file=config_path().name,
        secrets=[SecretInfo(**s.model_dump(), set=secret_is_set(s.key)) for s in SECRETS],
        widgets=[WidgetInfo(id=w.id, privacy=w.privacy) for w in app.state.widgets.values()],
    )


async def apply(app: FastAPI, new: Config, *, secrets_changed: bool = False) -> None:
    """Make the running server use `new` at once, then refetch widgets and tell open tabs."""
    st = app.state
    old: Config = st.config
    st.config = new
    st.cache.ctx.config = new
    st.privacy.config = new.privacy
    if secrets_changed or old.privacy.obs != new.privacy.obs:
        await stop_watcher(st.obs_task)
        st.privacy.set_obs_connection(False, None)
        st.obs_task = start_watcher(st.privacy, new.privacy.obs, obs_password())
    if secrets_changed:
        st.widgets["twitch"]._token = None  # the client ID or secret may have changed
    st.privacy._changed()  # indicator settings, OBS triggers and levels may differ: re-send the state

    async def refetch() -> None:
        widgets = [w for w in st.widgets.values() if w.ttl > 0]
        await asyncio.gather(*(st.cache.refresh(w, again=True) for w in widgets))
        st.bus.publish("config", {})  # open tabs reload their data

    task = asyncio.create_task(refetch())
    st.background.add(task)
    task.add_done_callback(st.background.discard)


@router.get("")
async def get_settings(request: Request) -> Settings:
    unlocked(request)
    return current(request.app)


@router.put("/config")
async def put_config(body: Config, request: Request) -> Settings:
    """Replace config.json with `body` (already checked against the schema) and apply it."""
    unlocked(request)
    save_config(body)
    await apply(request.app, body)
    return current(request.app)


class GroupOrder(BaseModel):
    group: str
    urls: list[str]


class BookmarkOrder(BaseModel):
    groups: list[GroupOrder]


def reorder_bookmarks(cfg: Config, order: BookmarkOrder) -> Config:
    """`cfg` with its bookmarks in the given order. Links may move between groups, but every group and every link
    must be accounted for exactly once: this only rearranges, it never adds or drops anything."""
    by_url = {b.url: b for g in cfg.bookmarks for b in g.items}
    sent = [u for g in order.groups for u in g.urls]
    if [g.group for g in order.groups] != [g.group for g in cfg.bookmarks]:
        raise HTTPException(409, "The bookmark groups changed: reload the page and try again")
    if len(set(sent)) != len(sent) or set(sent) != set(by_url) or len(by_url) != sum(len(g.items) for g in cfg.bookmarks):
        raise HTTPException(409, "The bookmarks changed: reload the page and try again")
    groups = [g.model_copy(update={"items": [by_url[u] for u in o.urls]}) for g, o in zip(cfg.bookmarks, order.groups)]
    return cfg.model_copy(update={"bookmarks": groups})


@router.put("/bookmark-order")
async def put_bookmark_order(body: BookmarkOrder, request: Request) -> Settings:
    """Rearrange bookmarks, from dragging them in the new tab's arrange mode."""
    unlocked(request)
    new = reorder_bookmarks(request.app.state.config, body)
    save_config(new)
    await apply(request.app, new)
    return current(request.app)


@router.put("/secrets")
async def put_secrets(body: SecretsUpdate, request: Request) -> Settings:
    """Set or clear secrets in .env. Nothing is written unless every value is acceptable."""
    unlocked(request)
    values = {k: v.strip() for k, v in body.values.items()}
    try:
        for k, v in values.items():
            check_secret(k, v)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    for k, v in values.items():
        set_secret(k, v)
    await apply(request.app, request.app.state.config, secrets_changed=True)
    return current(request.app)


class CalendarSource(BaseModel):
    name: str  # as the calendar names itself, once read; "Calendar N" until then or if it can't be read
    failed: bool = False


class NewCalendar(BaseModel):
    url: str = Field(min_length=8, max_length=500)


def calendar_sources(app: FastAPI) -> list[CalendarSource]:
    """Your calendars by name, in order. Their addresses are secret and never sent to the page."""
    cached = app.state.cache._read("calendar")  # (data, time) of the last good read, or None
    data = cached[0] if cached else {}
    names = list(data.get("calendars") or [])
    failed = set(data.get("failed") or [])
    out = []
    for i, _ in enumerate(calendar_urls()):
        name = names[i] if i < len(names) and names[i] else f"Calendar {i + 1}"
        out.append(CalendarSource(name=name, failed=name in failed))
    return out


async def _save_calendars(request: Request, urls: list[str]) -> list[CalendarSource]:
    set_secret(CALENDAR_SECRET, ",".join(urls))
    st = request.app.state
    await st.cache.refresh(st.widgets["calendar"], again=True)  # read it now, so its name shows
    st.bus.publish("config", {})  # open tabs reload their data
    return calendar_sources(request.app)


@router.get("/calendars")
async def get_calendars(request: Request) -> list[CalendarSource]:
    unlocked(request)
    return calendar_sources(request.app)


@router.post("/calendars")
async def add_calendar(body: NewCalendar, request: Request) -> list[CalendarSource]:
    """Add one calendar by its secret iCal address."""
    unlocked(request)
    url = body.url.strip()
    if not is_calendar_url(url):
        raise HTTPException(422, "Paste the calendar's iCal address: it starts with https:// or webcal://")
    try:
        check_secret(CALENDAR_SECRET, url)
    except ValueError:
        raise HTTPException(422, "That address has spaces or unusual characters in it") from None
    urls = calendar_urls()
    if url in urls:
        raise HTTPException(409, "That calendar is already added")
    return await _save_calendars(request, urls + [url])


@router.delete("/calendars/{index}")
async def remove_calendar(index: int, request: Request) -> list[CalendarSource]:
    """Remove the calendar at `index` (its place in the list)."""
    unlocked(request)
    urls = calendar_urls()
    if not 0 <= index < len(urls):
        raise HTTPException(404, "No such calendar: reload the page")
    return await _save_calendars(request, urls[:index] + urls[index + 1:])


@router.get("/geocode")
async def geocode(request: Request, q: str = Query(min_length=2, max_length=100)) -> list[Place]:
    """Places matching `q`, for picking the weather location."""
    unlocked(request)
    try:
        r = await request.app.state.cache.ctx.http.get(
            GEOCODE_API, params={"name": q, "count": 8, "language": "en", "format": "json"}, timeout=8)
        r.raise_for_status()
    except Exception as exc:
        log.info("geocode failed: %s", exc)
        raise HTTPException(502, "Couldn't reach the place search") from None
    places = []
    for p in r.json().get("results") or []:
        region = ", ".join(x for x in (p.get("admin1"), p.get("country")) if x)
        if "latitude" in p and "longitude" in p and p.get("timezone"):
            places.append(Place(name=p.get("name", ""), region=region, latitude=p["latitude"],
                                longitude=p["longitude"], timezone=p["timezone"]))
    return places
