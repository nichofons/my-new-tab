import json
import os

import httpx

from conftest import EXT
from server import config
from server.routes_settings import GEOCODE_API


def settings(client):
    r = client.get("/api/settings", headers=EXT)
    assert r.status_code == 200
    return r.json()


def test_read_settings(client):
    s = settings(client)
    assert s["file"] == "config.example.json"
    assert s["config"]["weather"]["name"] == "Seattle"
    assert s["config"]["twitch"]["channels"] == ["example_channel_1", "example_channel_2"]
    keys = {x["key"]: x for x in s["secrets"]}
    assert keys["TWITCH_CLIENT_ID"]["set"] is False and keys["TWITCH_CLIENT_ID"]["group"] == "Twitch"
    assert {"id": "tasks", "privacy": "hide"} in s["widgets"]


def test_save_config_writes_file_and_applies(client):
    cfg = settings(client)["config"]
    cfg["weather"]["name"] = "Tokyo"
    cfg["twitch"]["channels"] = ["someone"]
    cfg["bookmarks"] = [{"group": "G", "safeOnStream": True, "items": [{"name": "X", "url": "https://x.org/"}]}]
    r = client.put("/api/settings/config", json=cfg, headers=EXT)
    assert r.status_code == 200 and r.json()["file"] == "config.json"
    saved = json.loads(config.OWN_CONFIG.read_text(encoding="utf-8"))
    assert saved["weather"]["name"] == "Tokyo"
    assert saved["anki"]["url"] == "http://127.0.0.1:8765"
    # The running server uses it at once: bookmarks come from the new config.
    data = client.get("/api/widgets/bookmarks?refresh=true", headers=EXT).json()["data"]
    assert data["groups"][0]["tiles"][0]["name"] == "X"
    assert settings(client)["config"]["twitch"]["channels"] == ["someone"]


def test_bad_config_is_refused_and_not_written(client):
    cfg = settings(client)["config"]
    cfg["weather"]["latitude"] = 123
    cfg["timezone"] = "Mars/Olympus"
    r = client.put("/api/settings/config", json=cfg, headers=EXT)
    assert r.status_code == 422
    locs = {tuple(e["loc"]) for e in r.json()["detail"]}
    assert ("body", "weather", "latitude") in locs and ("body", "timezone") in locs
    assert not config.OWN_CONFIG.exists()


def test_privacy_change_applies(client):
    cfg = settings(client)["config"]
    cfg["privacy"]["showIndicator"] = False
    client.put("/api/settings/config", json=cfg, headers=EXT)
    assert client.get("/api/privacy", headers=EXT).json()["showIndicator"] is False


def test_secrets_are_write_only(client):
    r = client.put("/api/settings/secrets", json={"values": {"TWITCH_CLIENT_ID": " abc123 "}}, headers=EXT)
    assert r.status_code == 200
    assert "abc123" not in r.text  # never sent back
    assert {x["key"]: x["set"] for x in r.json()["secrets"]}["TWITCH_CLIENT_ID"] is True
    assert os.environ["TWITCH_CLIENT_ID"] == "abc123"
    env = config.ENV_FILE.read_text(encoding="utf-8")
    assert "TWITCH_CLIENT_ID=abc123" in env
    assert "# Twitch" in env  # made from .env.example, comments and all
    # Clearing
    client.put("/api/settings/secrets", json={"values": {"TWITCH_CLIENT_ID": ""}}, headers=EXT)
    assert {x["key"]: x["set"] for x in settings(client)["secrets"]}["TWITCH_CLIENT_ID"] is False


def test_secrets_turn_on_twitch(client):
    client.put("/api/settings/secrets", json={"values": {"TWITCH_CLIENT_ID": "a", "TWITCH_CLIENT_SECRET": "b"}},
               headers=EXT)
    assert config.twitch_credentials() == ("a", "b")


def test_bad_secrets_are_refused(client):
    for values in ({"PATH": "x"}, {"TWITCH_CLIENT_ID": "two words"}, {"TWITCH_CLIENT_ID": "a\nEVIL=1"},
                   {"TWITCH_CLIENT_ID": "ok", "TWITCH_CLIENT_SECRET": "x" * 501}):
        r = client.put("/api/settings/secrets", json={"values": values}, headers=EXT)
        assert r.status_code == 422, values
    assert not config.ENV_FILE.exists()  # nothing written, not even the valid one


def test_locked_in_privacy_mode(client):
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    assert client.get("/api/settings", headers=EXT).status_code == 423
    cfg = json.loads(config.EXAMPLE_CONFIG.read_text(encoding="utf-8"))
    assert client.put("/api/settings/config", json=cfg, headers=EXT).status_code == 423
    assert client.put("/api/settings/secrets", json={"values": {"TWITCH_CLIENT_ID": "x"}},
                      headers=EXT).status_code == 423


def test_web_pages_cannot_use_it(client):
    r = client.put("/api/settings/secrets", json={"values": {"TWITCH_CLIENT_ID": "x"}},
                   headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_geocode(client):
    client.mock.get(url__startswith=GEOCODE_API).mock(return_value=httpx.Response(200, json={"results": [
        {"name": "Portland", "admin1": "Oregon", "country": "United States",
         "latitude": 45.52, "longitude": -122.68, "timezone": "America/Los_Angeles"},
        {"name": "Nowhere"},  # incomplete: skipped
    ]}))
    r = client.get("/api/settings/geocode?q=portland", headers=EXT)
    assert r.json() == [{"name": "Portland", "region": "Oregon, United States", "latitude": 45.52,
                         "longitude": -122.68, "timezone": "America/Los_Angeles"}]


def _two_groups(client):
    cfg = settings(client)["config"]
    cfg["bookmarks"] = [
        {"group": "A", "safeOnStream": True, "items": [{"name": "1", "url": "https://1.org/"}, {"name": "2", "url": "https://2.org/"}]},
        {"group": "B", "safeOnStream": False, "items": [{"name": "3", "url": "https://3.org/"}]},
    ]
    assert client.put("/api/settings/config", json=cfg, headers=EXT).status_code == 200


def test_reorder_bookmarks_moves_links_between_groups(client):
    _two_groups(client)
    order = {"groups": [{"group": "A", "urls": ["https://2.org/"]}, {"group": "B", "urls": ["https://3.org/", "https://1.org/"]}]}
    r = client.put("/api/settings/bookmark-order", json=order, headers=EXT)
    assert r.status_code == 200
    saved = json.loads(config.OWN_CONFIG.read_text(encoding="utf-8"))["bookmarks"]
    assert [[b["name"] for b in g["items"]] for g in saved] == [["2"], ["3", "1"]]
    assert [g["safeOnStream"] for g in saved] == [True, False]  # group settings stay with the group
    data = client.get("/api/widgets/bookmarks?refresh=true", headers=EXT).json()["data"]
    assert [t["name"] for t in data["groups"][1]["tiles"]] == ["3", "1"]


def test_reorder_bookmarks_never_adds_or_drops(client):
    _two_groups(client)
    put = lambda groups: client.put("/api/settings/bookmark-order", json={"groups": groups}, headers=EXT).status_code
    assert put([{"group": "A", "urls": ["https://1.org/", "https://2.org/"]}, {"group": "B", "urls": []}]) == 409  # dropped 3
    assert put([{"group": "A", "urls": ["https://1.org/", "https://2.org/", "https://3.org/", "https://x.org/"]},
                {"group": "B", "urls": []}]) == 409  # added one
    assert put([{"group": "A", "urls": ["https://1.org/", "https://1.org/"]}, {"group": "B", "urls": ["https://3.org/"]}]) == 409
    assert put([{"group": "B", "urls": ["https://3.org/"]}, {"group": "A", "urls": ["https://1.org/", "https://2.org/"]}]) == 409
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    assert put([{"group": "A", "urls": ["https://2.org/", "https://1.org/"]}, {"group": "B", "urls": ["https://3.org/"]}]) == 423
