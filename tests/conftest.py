import json
from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from server import db
from server.app import app
from server.config import PORT, ROOT
from server.widgets.weather import API as WEATHER_API

FIXTURES = Path(__file__).parent / "fixtures"
EXT = {"Origin": "moz-extension://abc-123"}


# Fake feeds for the news sources in config.example.json. Automaton fails, to exercise that path.
FEEDS = {
    "https://www.rockpapershotgun.com/feed": "feed_rss.xml",
    "https://www.pcgamer.com/rss/": "feed_media.xml",
    "https://slate.com/feeds/all.rss": "feed_rss.xml",
}
FAILING_FEED = "https://automaton-media.com/en/feed/"


@pytest.fixture(autouse=True)
def example_config(monkeypatch):
    """Tests always use config.example.json, never your own config.json."""
    monkeypatch.setattr("server.config.config_path", lambda: ROOT / "config.example.json")
    # ...and never your .env: no real secrets, and Twitch starts out not set up.
    monkeypatch.setattr("server.config.load_dotenv", lambda *a, **k: None)
    for name in ("TWITCH_CLIENT_ID", "TWITCH_CLIENT_SECRET", "OBS_WEBSOCKET_PASSWORD"):
        monkeypatch.delenv(name, raising=False)


def mock_feeds(mock: respx.MockRouter) -> None:
    for url, name in FEEDS.items():
        mock.get(url).mock(return_value=httpx.Response(200, content=(FIXTURES / name).read_bytes()))
    mock.get(FAILING_FEED).mock(return_value=httpx.Response(503))


@pytest.fixture
def client(tmp_path, monkeypatch):
    """The real app on a throwaway database, with outside APIs mocked and OBS turned off."""
    real_connect = db.connect
    monkeypatch.setattr("server.app.connect", lambda: real_connect(tmp_path / "test.db"))
    monkeypatch.setenv("NEWTAB_OBS", "off")
    weather = json.loads((FIXTURES / "open_meteo_seattle.json").read_text())
    # TestClient itself isn't affected by respx; only the server's outgoing calls are.
    with respx.mock(assert_all_called=False) as mock:
        mock.get(WEATHER_API).mock(return_value=httpx.Response(200, json=weather))
        mock_feeds(mock)
        with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as c:
            c.mock = mock  # tests can add more fake outside responses
            yield c
