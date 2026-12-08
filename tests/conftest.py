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
EXT = {"Origin": "moz-extension://abc-123"}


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
        with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as c:
            yield c
