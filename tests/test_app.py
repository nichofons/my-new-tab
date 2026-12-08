import json
from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from server import db
from server.app import app
from server.config import PORT
from server.widgets.weather import API as WEATHER_API

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def client(tmp_path, monkeypatch):
    real_connect = db.connect
    monkeypatch.setattr("server.app.connect", lambda: real_connect(tmp_path / "test.db"))
    weather = json.loads((FIXTURES / "open_meteo_seattle.json").read_text())
    # No real network in tests: outside APIs are mocked (TestClient itself isn't affected by respx).
    with respx.mock(assert_all_called=False) as mock:
        mock.get(WEATHER_API).mock(return_value=httpx.Response(200, json=weather))
        with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as c:
            yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert "version" in r.json()


def test_bootstrap_has_every_widget(client):
    r = client.get("/api/bootstrap", headers={"Origin": "moz-extension://abc-123"})
    assert r.status_code == 200
    body = r.json()
    assert body["widgets"]["bookmarks"]["data"]["groups"]
    assert body["widgets"]["weather"]["data"]["location"] == "Seattle"
    assert r.headers["access-control-allow-origin"] == "moz-extension://abc-123"


def test_rejects_web_page_origin(client):
    r = client.get("/api/bootstrap", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_rejects_foreign_host(client):
    # A DNS-rebinding page would arrive with its own hostname in Host.
    r = client.get("/api/health", headers={"Host": "evil.example:7777"})
    assert r.status_code == 403


def test_favicon_only_for_bookmarked_domains(client):
    # Not in the bookmarks, so the server refuses to fetch it (no open proxy / SSRF).
    assert client.get("/api/favicon/169.254.169.254").status_code == 404
    assert client.get("/api/favicon/evil.example").status_code == 404


def test_unknown_widget_404(client):
    assert client.get("/api/widgets/nope").status_code == 404
