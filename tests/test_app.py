import pytest
from fastapi.testclient import TestClient

from server import db
from server.app import app
from server.config import PORT


@pytest.fixture
def client(tmp_path, monkeypatch):
    real_connect = db.connect
    monkeypatch.setattr("server.app.connect", lambda: real_connect(tmp_path / "test.db"))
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
    assert r.headers["access-control-allow-origin"] == "moz-extension://abc-123"


def test_rejects_web_page_origin(client):
    r = client.get("/api/bootstrap", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_rejects_foreign_host(client):
    # A DNS-rebinding page would arrive with its own hostname in Host.
    r = client.get("/api/health", headers={"Host": "evil.example:7777"})
    assert r.status_code == 403


def test_unknown_widget_404(client):
    assert client.get("/api/widgets/nope").status_code == 404
