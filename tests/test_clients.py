"""LAN clients: other devices reading new-tab with a token (server/clients.py)."""

import pytest

from server import clients
from server.clients import Client, ClientList
from server.config import PORT

LAN = {"Host": f"192.168.1.10:{PORT}"}


@pytest.fixture
def lan(client, tmp_path, monkeypatch):
    path = tmp_path / "clients.json"
    monkeypatch.setattr(clients, "CLIENTS_FILE", path)
    clients.save(ClientList(clients=[
        Client(name="tablet", token="tab-token", profile="stream", widgets=["weather", "twitch"],
               origins=["http://192.168.1.10:3000"]),
        Client(name="pc2", token="pc2-token"),
    ]), path)
    client.app.state.config.lan.enabled = True
    yield client
    client.app.state.config.lan.enabled = False


def test_lan_host_refused_when_lan_is_off(client):
    assert client.get("/api/health", headers=LAN).status_code == 403


def test_lan_needs_a_token(lan):
    assert lan.get("/api/health", headers=LAN).status_code == 401
    assert lan.get("/api/health?token=wrong", headers=LAN).status_code == 401
    assert lan.get("/api/health?token=tab-token", headers=LAN).status_code == 200
    assert lan.get("/api/health", headers={**LAN, "Authorization": "Bearer pc2-token"}).status_code == 200


def test_lan_client_reads_only_its_widgets(lan):
    assert lan.get("/api/widgets/weather?token=tab-token", headers=LAN).status_code == 200
    assert lan.get("/api/widgets/tasks?token=tab-token", headers=LAN).status_code == 403
    assert lan.get("/api/widgets/tasks?token=pc2-token", headers=LAN).status_code == 200  # no list: all widgets


def test_lan_client_cannot_write(lan):
    r = lan.post("/api/privacy?token=pc2-token", headers=LAN, json={"mode": "off"})
    assert r.status_code == 403
    assert lan.get("/api/tasks?token=pc2-token", headers=LAN).status_code == 403
    assert lan.get("/api/bootstrap?token=pc2-token", headers=LAN).status_code == 403


def test_client_bootstrap_has_only_its_widgets_and_its_profile(lan):
    body = lan.get("/api/client?token=tab-token", headers=LAN).json()
    assert body["client"] == "tablet"
    assert set(body["widgets"]) == {"weather", "twitch"}
    assert body["privacy"]["active"] is True  # "stream" profile: always the on-stream view
    # Asking for another profile doesn't change it.
    body = lan.get("/api/client?token=tab-token&profile=everyday", headers=LAN).json()
    assert body["privacy"]["active"] is True


def test_client_bootstrap_is_not_for_this_pc(client):
    assert client.get("/api/client").status_code == 404


def test_lan_cors_only_for_the_clients_origins(lan):
    ok = {**LAN, "Origin": "http://192.168.1.10:3000"}
    r = lan.get("/api/widgets/weather?token=tab-token", headers=ok)
    assert r.status_code == 200 and r.headers["Access-Control-Allow-Origin"] == ok["Origin"]
    pre = lan.options("/api/widgets/weather", headers={**ok, "Access-Control-Request-Method": "GET"})
    assert pre.status_code == 200
    bad = {**LAN, "Origin": "https://evil.example"}
    assert lan.get("/api/widgets/weather?token=tab-token", headers=bad).status_code == 403
    assert lan.options("/api/widgets/weather", headers=bad).status_code == 401


def test_this_pc_unchanged_with_lan_on(lan):
    assert lan.get("/api/bootstrap", headers={"Origin": "moz-extension://abc-123"}).status_code == 200
    assert lan.get("/api/health", headers={"Origin": "https://evil.example"}).status_code == 403


def test_tablet_pages_load_without_a_token_but_data_needs_one(lan, tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "tablet.html").write_text("<html></html>")
    (dist / "assets" / "a.js").write_text("x")
    monkeypatch.setattr("server.app.TABLET_DIST", dist)
    assert lan.get("/tp/live", headers=LAN).status_code == 200
    assert lan.get("/tp/assets/a.js", headers=LAN).status_code == 200
    assert lan.get("/tp/assets/..%2F..%2Fconfig.json", headers=LAN).status_code in (401, 403, 404)
    assert lan.get("/api/client", headers=LAN).status_code == 401


def test_tablet_pages_call_home_without_cors(lan):
    same = {**LAN, "Origin": f"http://{LAN['Host']}"}
    assert lan.get("/api/client?token=tab-token", headers=same).status_code == 200


def test_tablet_assets_load_with_their_own_origin(lan, tmp_path, monkeypatch):
    # Module scripts are fetched in CORS mode, so the browser sends the page's own origin.
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "assets" / "a.js").write_text("x")
    monkeypatch.setattr("server.app.TABLET_DIST", dist)
    same = {**LAN, "Origin": f"http://{LAN['Host']}"}
    assert lan.get("/tp/assets/a.js", headers=same).status_code == 200
    assert lan.get("/tp/assets/a.js", headers={**LAN, "Origin": "https://evil.example"}).status_code == 401


def test_lan_clients_get_no_event_stream(lan):
    # Long-lived streams used up the browser's 6 connections per server and stalled tiles; clients poll instead.
    assert lan.get("/api/events?token=pc2-token", headers=LAN).status_code == 403
