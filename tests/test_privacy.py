import sqlite3

from conftest import EXT
from server.config import ObsConfig, PrivacyConfig
from server.privacy import PrivacyState


def make_state(**cfg) -> PrivacyState:
    return PrivacyState(sqlite3.connect(":memory:"), PrivacyConfig(**cfg))


# ---- the rules ---------------------------------------------------------------------------------


def test_off_by_default():
    s = make_state()
    assert not s.active and s.info().reason == "off"


def test_streaming_turns_it_on_and_off():
    s = make_state()
    s.set_obs_connection(True)
    s.set_output("streaming", True)
    assert s.active and s.info().reason == "obs-live"
    s.set_output("streaming", False)
    assert not s.active


def test_only_configured_triggers_count():
    s = make_state()  # default trigger: streaming only
    s.set_obs_connection(True)
    s.set_output("recording", True)
    assert not s.active
    s2 = make_state(obs=ObsConfig(triggers=["streaming", "recording"]))
    s2.set_output("recording", True)
    assert s2.active


def test_lost_connection_mid_stream_stays_private():
    s = make_state()
    s.set_obs_connection(True)
    s.set_output("streaming", True)
    s.set_obs_connection(False, "connection lost")
    info = s.info()
    assert info.active and info.reason == "obs-unconfirmed"


def test_restart_mid_stream_stays_private():
    conn = sqlite3.connect(":memory:")
    s = PrivacyState(conn, PrivacyConfig())
    s.set_output("streaming", True)
    restarted = PrivacyState(conn, PrivacyConfig())  # same database, OBS not connected yet
    assert restarted.active


def test_manual_overrides():
    s = make_state()
    s.set_manual("on")
    assert s.active and s.info().reason == "manual-on"
    s.set_manual("off")
    s.set_output("streaming", True)
    # A new stream cancels a forgotten manual "off".
    assert s.manual == "auto" and s.active


def test_manual_off_during_a_stream_is_respected():
    s = make_state()
    s.set_output("streaming", True)
    s.set_manual("off")
    assert not s.active and s.info().reason == "manual-off"


def test_obs_disabled_ignores_obs():
    s = make_state(obs=ObsConfig(enabled=False))
    s.set_output("streaming", True)
    assert not s.active


def test_subscribers_hear_changes():
    s = make_state()
    q = s.bus.subscribe()
    s.set_manual("on")
    event, info = q.get_nowait()
    assert event == "privacy" and info.active is True
    s.bus.unsubscribe(q)
    s.set_manual("off")
    assert q.empty()


def test_sse_message_format():
    from server.app import sse

    msg = sse("privacy", make_state().info())
    head, data, end = msg.split("\n", 2)
    assert head == "event: privacy"
    assert data.startswith("data: {") and '"active":false' in data
    assert end == "\n"  # each message ends with a blank line


# ---- what the API sends ------------------------------------------------------------------------


def bootstrap(client):
    r = client.get("/api/bootstrap", headers=EXT)
    assert r.status_code == 200
    return r.json()


def test_bootstrap_normal_mode_sends_everything(client):
    body = bootstrap(client)
    assert body["privacy"]["active"] is False
    assert body["widgets"]["weather"]["data"]["location"] == "Seattle"
    groups = [g["name"] for g in body["widgets"]["bookmarks"]["data"]["groups"]]
    assert "Daily" in groups


def test_privacy_mode_redacts_on_the_server(client):
    r = client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    assert r.status_code == 200 and r.json()["active"] is True

    body = bootstrap(client)
    assert body["privacy"]["active"] is True
    weather = body["widgets"]["weather"]
    assert weather["privacy"] == "redact" and weather["data"]["location"] == ""
    assert weather["data"]["current"]["temperature"]  # the forecast itself is still there
    groups = body["widgets"]["bookmarks"]["data"]["groups"]
    assert groups and all(g["safeOnStream"] for g in groups)
    # The private group's sites are nowhere in the response.
    assert "ankiweb.net" not in str(body)

    # Same rules for the single-widget endpoint.
    single = client.get("/api/widgets/weather", headers=EXT).json()
    assert single["data"]["location"] == ""


def test_hide_level_sends_no_data(client):
    client.app.state.privacy.config.widgets["weather"] = "hide"
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    weather = bootstrap(client)["widgets"]["weather"]
    assert weather == {"data": None, "updatedAt": weather["updatedAt"], "error": None,
                       "privacy": "hide", "hidden": True}


def test_manual_mode_rejects_bad_values(client):
    assert client.post("/api/privacy", json={"mode": "maybe"}, headers=EXT).status_code == 422


def test_web_pages_cannot_toggle_privacy(client):
    r = client.post("/api/privacy", json={"mode": "off"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
