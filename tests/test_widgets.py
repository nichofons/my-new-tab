import datetime as dt
import json
import sqlite3
from pathlib import Path

import httpx
import pytest
import respx

from server.config import load_config
from server.favicons import Favicons, icon_candidates
from server.widgets.base import WidgetContext
from server.widgets.bookmarks import BookmarksWidget
from server.widgets.weather import API, WeatherWidget, describe

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
async def ctx():
    async with httpx.AsyncClient() as http:
        yield WidgetContext(config=load_config(), http=http, db=sqlite3.connect(":memory:"))


@respx.mock
async def test_weather_parses_open_meteo(ctx):
    raw = json.loads((FIXTURES / "open_meteo_seattle.json").read_text())
    route = respx.get(API).mock(return_value=httpx.Response(200, json=raw))

    data = await WeatherWidget().fetch(ctx)

    params = route.calls[0].request.url.params
    assert params["temperature_unit"] == "fahrenheit"
    assert params["latitude"] == "47.6062"
    assert data.location == "Seattle"
    assert data.units.temperature == "°F"
    assert data.current.temperature == raw["current"]["temperature_2m"]
    assert len(data.hourly) == 12
    assert len(data.daily) == 7
    assert data.daily[0].icon in {"clear", "partly", "cloudy", "fog", "drizzle", "rain", "sleet", "snow", "thunder"}

    # Times carry the location's zone (Seattle is UTC-8 in December) and dates are real dates.
    assert data.current.time.utcoffset() == dt.timedelta(hours=-8)
    assert data.current.time.isoformat(timespec="minutes").startswith(raw["current"]["time"])
    assert data.daily[0].date == dt.date.fromisoformat(raw["daily"]["time"][0])
    assert data.daily[0].sunrise < data.daily[0].sunset
    assert data.hourly[1].time - data.hourly[0].time == dt.timedelta(hours=1)
    # JSON for the page: ISO strings with the offset appended.
    dumped = data.model_dump(mode="json")
    assert dumped["current"]["time"].endswith("-08:00")
    assert dumped["daily"][0]["date"] == raw["daily"]["time"][0]


@respx.mock
async def test_weather_raises_on_http_error(ctx):
    respx.get(API).mock(return_value=httpx.Response(500))
    with pytest.raises(httpx.HTTPStatusError):
        await WeatherWidget().fetch(ctx)


def test_unknown_weather_code_has_fallback():
    assert describe(12345) == ("Unknown", "cloudy")


async def test_bookmarks_have_domains(ctx):
    data = await BookmarksWidget().fetch(ctx)
    tiles = [t for g in data.groups for t in g.tiles]
    assert tiles and all(t.domain and "/" not in t.domain for t in tiles)


def test_icon_candidates_prefers_declared_icons():
    html = """<link rel="icon" href="/small.png" sizes="16x16">
              <link rel="apple-touch-icon" href="/touch.png">
              <link rel="shortcut icon" href="https://cdn.example/fav.ico">"""
    urls = icon_candidates("https://site.example/page", html)
    assert urls[0] == "https://site.example/touch.png"
    assert urls[-1] == "https://site.example/favicon.ico"
    assert "https://site.example/small.png" in urls


@respx.mock
async def test_favicon_fetch_and_cache(tmp_path):
    from server.db import connect

    respx.get("https://site.example/").mock(return_value=httpx.Response(
        200, html='<link rel="icon" href="/i.png">', headers={"content-type": "text/html"}))
    icon_route = respx.get("https://site.example/i.png").mock(return_value=httpx.Response(
        200, content=b"\x89PNG...", headers={"content-type": "image/png"}))

    async with httpx.AsyncClient() as http:
        fav = Favicons(connect(tmp_path / "t.db"), http)
        assert await fav.get("site.example") == ("image/png", b"\x89PNG...")
        assert await fav.get("site.example") == ("image/png", b"\x89PNG...")
    assert icon_route.call_count == 1  # second call served from SQLite


async def test_settings_change_refetches_after_a_running_fetch(ctx, tmp_path):
    import asyncio

    from pydantic import BaseModel

    from server.cache import WidgetCache
    from server.db import connect
    from server.widgets.base import Widget

    class Out(BaseModel):
        value: str

    gate = asyncio.Event()

    class Slow(Widget):
        id = "slow"
        model = Out

        async def fetch(self, ctx):
            seen = ctx.config.theme  # the settings this fetch started with
            await gate.wait()
            return Out(value=seen)

    cache = WidgetCache(connect(tmp_path / "t.db"), ctx)
    w = Slow()
    ctx.config.theme = "old"
    first = asyncio.create_task(cache.refresh(w))
    await asyncio.sleep(0)
    ctx.config.theme = "new"  # settings change while the first fetch is running
    second = asyncio.create_task(cache.refresh(w, again=True))
    await asyncio.sleep(0)
    gate.set()
    await asyncio.gather(first, second)
    assert (await cache.get(w))["data"] == {"value": "new"}
