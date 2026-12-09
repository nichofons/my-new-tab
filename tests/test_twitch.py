import httpx
import pytest

from server.app import WIDGETS
from server.widgets.twitch import HELIX, TOKEN_URL, channel_logins, normalize

from conftest import EXT

# config.example.json lists example_channel_1 and example_channel_2.
USERS = {"data": [
    {"login": "example_channel_1", "display_name": "Example_Channel_1",
     "profile_image_url": "https://static-cdn.jtvnw.net/jtv_user_pictures/one-300x300.png"},
    {"login": "example_channel_2", "display_name": "ExampleTwo",
     "profile_image_url": "https://static-cdn.jtvnw.net/jtv_user_pictures/two-300x300.png"},
]}
STREAMS = {"data": [{
    "user_login": "example_channel_2", "user_name": "ExampleTwo", "type": "live",
    "title": "Speedrunning things", "game_name": "Celeste", "viewer_count": 1234,
    "started_at": "2026-12-08T17:00:00Z",
}]}


@pytest.fixture
def twitch(client, monkeypatch):
    """Credentials set and Twitch's API faked. Returns the routes so tests can change them."""
    monkeypatch.setenv("TWITCH_CLIENT_ID", "cid")
    monkeypatch.setenv("TWITCH_CLIENT_SECRET", "secret")
    WIDGETS["twitch"]._token = None
    m = client.mock
    routes = {
        "token": m.post(TOKEN_URL).mock(return_value=httpx.Response(
            200, json={"access_token": "tok", "expires_in": 5000000, "token_type": "bearer"})),
        "users": m.get(url__startswith=f"{HELIX}/users").mock(return_value=httpx.Response(200, json=USERS)),
        "streams": m.get(url__startswith=f"{HELIX}/streams").mock(return_value=httpx.Response(200, json=STREAMS)),
    }
    yield routes
    WIDGETS["twitch"]._token = None


def get(client):
    r = client.get("/api/widgets/twitch?refresh=true", headers=EXT)
    assert r.status_code == 200
    return r.json()


def test_normalize():
    assert normalize("https://www.twitch.tv/Foo_Bar/") == "foo_bar"
    assert normalize("@Foo") == "foo"
    assert normalize("  foo ") == "foo"
    assert channel_logins(["a", "A", "bad name!", "twitch.tv/b"]) == (["a", "b"], ["bad name!"])


def test_setup_needed_without_credentials(client):
    data = get(client)["data"]
    assert data["setupNeeded"] is True
    assert [c["login"] for c in data["channels"]] == ["example_channel_1", "example_channel_2"]
    assert not any(c["live"] for c in data["channels"])


def test_live_first_with_details(client, twitch):
    data = get(client)["data"]
    assert data["setupNeeded"] is False and data["unknown"] == []
    live, off = data["channels"]
    assert live["login"] == "example_channel_2" and live["live"] is True
    assert live["title"] == "Speedrunning things" and live["game"] == "Celeste" and live["viewers"] == 1234
    assert live["startedAt"].startswith("2026-12-08T17:00:00")
    assert live["thumbnail"] == "/api/twitch/thumb/example_channel_2"
    assert off == {**off, "login": "example_channel_1", "name": "Example_Channel_1", "live": False,
                   "thumbnail": None, "avatar": "/api/twitch/avatar/example_channel_1"}
    # One token, sent with the client ID on every Helix call; all logins asked for in one call.
    req = twitch["streams"].calls.last.request
    assert req.headers["Authorization"] == "Bearer tok" and req.headers["Client-Id"] == "cid"
    assert req.url.params.get_list("user_login") == ["example_channel_1", "example_channel_2"]


def test_token_and_users_are_reused(client, twitch):
    get(client)
    get(client)
    assert twitch["token"].call_count == 1
    assert twitch["users"].call_count == 1  # names and avatars are kept for a day
    assert twitch["streams"].call_count == 2


def test_expired_token_is_replaced(client, twitch):
    get(client)
    twitch["streams"].side_effect = [httpx.Response(401), httpx.Response(200, json=STREAMS)]
    data = get(client)["data"]
    assert data["channels"][0]["live"] is True
    assert twitch["token"].call_count == 2


def test_bad_credentials_keep_last_data(client, twitch):
    get(client)
    WIDGETS["twitch"]._token = None
    twitch["token"].mock(return_value=httpx.Response(400, json={"message": "invalid client"}))
    entry = get(client)
    assert "TWITCH_CLIENT_ID" in entry["error"]
    assert entry["data"]["channels"][0]["live"] is True  # still showing the last good result


def test_unknown_channel_is_reported(client, twitch):
    twitch["users"].mock(return_value=httpx.Response(200, json={"data": USERS["data"][1:]}))
    data = get(client)["data"]
    assert data["unknown"] == ["example_channel_1"]
    assert [c["login"] for c in data["channels"]] == ["example_channel_2"]


def test_in_bootstrap_and_public_in_privacy_mode(client, twitch):
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    get(client)
    entry = client.get("/api/bootstrap", headers=EXT).json()["widgets"]["twitch"]
    assert entry["hidden"] is False and entry["privacy"] == "public"
    assert entry["data"]["channels"][0]["live"] is True


def test_images_only_for_your_channels(client, twitch):
    m = client.mock
    m.get("https://static-cdn.jtvnw.net/previews-ttv/live_user_example_channel_2-440x248.jpg").mock(
        return_value=httpx.Response(200, content=b"jpg", headers={"content-type": "image/jpeg"}))
    m.get("https://static-cdn.jtvnw.net/jtv_user_pictures/one-300x300.png").mock(
        return_value=httpx.Response(200, content=b"png", headers={"content-type": "image/png"}))
    get(client)
    r = client.get("/api/twitch/thumb/example_channel_2", headers=EXT)
    assert r.status_code == 200 and r.content == b"jpg" and "max-age=120" in r.headers["cache-control"]
    r = client.get("/api/twitch/avatar/Example_Channel_1", headers=EXT)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert client.get("/api/twitch/thumb/someone_else", headers=EXT).status_code == 404
    assert client.get("/api/twitch/avatar/..%2Fetc", headers=EXT).status_code == 404
