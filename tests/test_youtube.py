import datetime as dt

import httpx
import pytest

from server.widgets.youtube import (API, FEED_URL, channel_entries, normalize, parse_channel_page,
                                    parse_duration)

from conftest import EXT

# config.example.json lists @ExampleHandle1 and @ExampleHandle2 for uploads, and @ExampleHandle1 for live streams.
ONE = "UC" + "a" * 22
TWO = "UC" + "b" * 22
NOW = dt.datetime.now(dt.timezone.utc)


def iso(hours_ago: float) -> str:
    return (NOW - dt.timedelta(hours=hours_ago)).isoformat()


def feed(channel_id: str, videos: list[tuple[str, str, float, bool]]) -> bytes:
    """An Atom feed like YouTube's: (video id, title, hours ago, is a Short)."""
    entries = "".join(f"""
  <entry>
    <id>yt:video:{vid}</id><yt:videoId>{vid}</yt:videoId><yt:channelId>{channel_id}</yt:channelId>
    <title>{title}</title>
    <link rel="alternate" href="https://www.youtube.com/{'shorts/' + vid if short else 'watch?v=' + vid}"/>
    <published>{iso(hours)}</published><updated>{iso(hours)}</updated>
  </entry>""" for vid, title, hours, short in videos)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom">
  <title>Channel</title>{entries}
</feed>""".encode()


FEEDS = {
    ONE: feed(ONE, [
        ("liveliveliv", "Live now", 2, False),
        ("upcomingupc", "Starting soon", 30, False),
        ("newvideo001", "New video", 5, False),
        ("shortshort1", "A short", 3, True),
        ("oldvideo001", "Old video", 24 * 10, False),
    ]),
    TWO: feed(TWO, [("newvideo002", "Other new video", 1, False)]),
}

CHANNELS = {
    "@examplehandle1": {"id": ONE, "snippet": {"title": "Example One", "thumbnails": {
        "default": {"url": "https://yt3.ggpht.com/abc=s88-c-k-c0x00ffffff-no-rj"}}}},
    "@examplehandle2": {"id": TWO, "snippet": {"title": "Example Two", "thumbnails": {}}},
}

VIDEOS = {
    "liveliveliv": {"snippet": {"title": "Live now!", "liveBroadcastContent": "live"},
                    "liveStreamingDetails": {"actualStartTime": iso(1.5), "concurrentViewers": "4321"},
                    "contentDetails": {"duration": "P0D"}},
    "upcomingupc": {"snippet": {"title": "Starting soon", "liveBroadcastContent": "upcoming"},
                    "liveStreamingDetails": {"scheduledStartTime": iso(-3)},
                    "contentDetails": {"duration": "P0D"}},
    "newvideo001": {"snippet": {"title": "New video", "liveBroadcastContent": "none"},
                    "contentDetails": {"duration": "PT12M5S"}},
    "shortshort1": {"snippet": {"title": "A short", "liveBroadcastContent": "none"},
                    "contentDetails": {"duration": "PT40S"}},
    "oldvideo001": {"snippet": {"title": "Old video", "liveBroadcastContent": "none"},
                    "contentDetails": {"duration": "PT1H"}},
    "newvideo002": {"snippet": {"title": "Other new video", "liveBroadcastContent": "none"},
                    "liveStreamingDetails": {"actualStartTime": iso(4), "actualEndTime": iso(2)},
                    "contentDetails": {"duration": "PT2H"}},
}


def api(request: httpx.Request) -> httpx.Response:
    params = request.url.params
    if request.url.path.endswith("/channels"):
        item = CHANNELS.get(params.get("forHandle", ""))
        return httpx.Response(200, json={"items": [item] if item else []})
    ids = params["id"].split(",")
    return httpx.Response(200, json={"items": [{"id": i, **VIDEOS[i]} for i in ids if i in VIDEOS]})


@pytest.fixture
def youtube(client):
    m = client.mock
    routes = {"api": m.get(url__startswith=API).mock(side_effect=api)}
    for cid, body in FEEDS.items():
        routes[cid] = m.get(FEED_URL.format(id=cid)).mock(return_value=httpx.Response(200, content=body))
    return routes


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "ytkey")


def get(client):
    r = client.get("/api/widgets/youtube?refresh=true", headers=EXT)
    assert r.status_code == 200
    body = r.json()
    assert body["error"] is None, body["error"]
    return body["data"]


def test_normalize():
    assert normalize("@Some.Name") == "@some.name"
    assert normalize("SomeName") == "@somename"
    assert normalize("https://www.youtube.com/@SomeName/videos") == "@somename"
    assert normalize(f"https://youtube.com/channel/{ONE}?si=x") == ONE
    assert normalize(ONE) == ONE
    assert normalize("@" + ONE) == ONE
    assert normalize("not a channel!") is None
    assert channel_entries(["@a_b_c", "@A_B_C", "bad name", ONE]) == (["@a_b_c", ONE], ["bad name"])


def test_parse_duration():
    assert parse_duration("PT1H2M3S") == 3723
    assert parse_duration("PT45S") == 45
    assert parse_duration("P0D") is None
    assert parse_duration("") is None


def test_parse_channel_page():
    page = (f'<link rel="canonical" href="https://www.youtube.com/channel/{ONE}">'
            '<meta property="og:title" content="Tom &amp; Jerry">'
            '<meta property="og:image" content="https://yt3.googleusercontent.com/x=s900-c">')
    assert parse_channel_page(page) == {"id": ONE, "name": "Tom & Jerry",
                                        "avatarUrl": "https://yt3.googleusercontent.com/x=s900-c"}
    assert parse_channel_page("<html></html>") is None


def test_sections_with_key(client, youtube, key):
    data = get(client)
    assert data["setupNeeded"] is False and data["unknown"] == [] and data["failed"] == []
    assert [c["name"] for c in data["channels"]] == ["Example One", "Example Two"]
    assert data["channels"][0]["avatar"] == f"/api/youtube/avatar/{ONE}"
    assert data["channels"][1]["avatar"] is None
    assert [(c["uploads"], c["live"]) for c in data["channels"]] == [(True, True), (True, False)]

    [live] = data["live"]
    assert live["id"] == "liveliveliv" and live["title"] == "Live now!" and live["viewers"] == 4321
    assert live["channel"] == "Example One" and live["thumbnail"] == "/api/youtube/thumb/liveliveliv"
    [up] = data["upcoming"]
    assert up["id"] == "upcomingupc" and up["scheduledStart"] is not None
    # Newest first; the Short and the 10-day-old video are left out; a finished stream dates from its start.
    assert [v["id"] for v in data["recent"]] == ["newvideo002", "newvideo001"]
    assert data["recent"][1]["duration"] == 725

    # One videos.list call for all candidates, with the key; each handle looked up once.
    calls = [c.request.url for c in youtube["api"].calls]
    assert all(u.params["key"] == "ytkey" for u in calls)
    assert sum(u.path.endswith("/videos") for u in calls) == 1
    assert sum(u.path.endswith("/channels") for u in calls) == 2


def test_upload_and_live_lists_are_separate(client, youtube, key):
    cfg = client.app.state.config
    cfg.youtube.channels = ["@ExampleHandle2"]
    cfg.youtube.liveChannels = ["@ExampleHandle1"]
    data = get(client)
    assert [(c["name"], c["uploads"], c["live"]) for c in data["channels"]] == [
        ("Example Two", True, False), ("Example One", False, True)]
    # Example One's streams, but not its uploads; Example Two's uploads.
    assert [v["id"] for v in data["live"]] == ["liveliveliv"]
    assert [v["id"] for v in data["upcoming"]] == ["upcomingupc"]
    assert [v["id"] for v in data["recent"]] == ["newvideo002"]

    # An upload channel's stream isn't shown as live.
    cfg.youtube.channels = ["@ExampleHandle1"]
    cfg.youtube.liveChannels = []
    data = get(client)
    assert data["live"] == [] and data["upcoming"] == []
    assert [v["id"] for v in data["recent"]] == ["newvideo001"]


def test_channels_are_looked_up_once(client, youtube, key):
    get(client)
    get(client)
    channel_calls = [c for c in youtube["api"].calls if c.request.url.path.endswith("/channels")]
    assert len(channel_calls) == 2


def test_shorts_and_window_from_config(client, youtube, key):
    cfg = client.app.state.config
    cfg.youtube.shorts = True
    cfg.youtube.recentHours = 24 * 30
    data = get(client)
    assert [v["id"] for v in data["recent"]] == ["shortshort1", "newvideo002", "newvideo001", "oldvideo001"]
    assert data["recent"][0]["short"] is True


def test_without_key_uses_channel_pages(client, youtube):
    page = (f'<link rel="canonical" href="https://www.youtube.com/channel/{ONE}">'
            '<meta property="og:title" content="Example One">'
            '<meta property="og:image" content="https://yt3.googleusercontent.com/pic=s900-c-k">')
    client.mock.get("https://www.youtube.com/@examplehandle1").mock(return_value=httpx.Response(200, text=page))
    client.mock.get("https://www.youtube.com/@examplehandle2").mock(return_value=httpx.Response(404))
    data = get(client)
    assert data["setupNeeded"] is True
    assert [c["name"] for c in data["channels"]] == ["Example One"]
    assert data["unknown"] == ["@examplehandle2"]
    # No live detection: everything recent is a plain video.
    assert data["live"] == [] and data["upcoming"] == []
    assert [v["id"] for v in data["recent"]] == ["liveliveliv", "newvideo001", "upcomingupc"]
    assert youtube["api"].call_count == 0


def test_one_failing_feed_is_reported(client, youtube, key):
    youtube[TWO].mock(return_value=httpx.Response(500))
    data = get(client)
    assert data["failed"] == ["Example Two"]
    assert [v["id"] for v in data["recent"]] == ["newvideo001"]


def test_bad_key_is_an_error(client, youtube, key):
    youtube["api"].mock(return_value=httpx.Response(400, json={
        "error": {"errors": [{"reason": "badRequest"}], "message": "API key not valid. Please pass a valid API key."}}))
    r = client.get("/api/widgets/youtube?refresh=true", headers=EXT)
    assert "didn't accept YOUTUBE_API_KEY" in r.json()["error"]


def test_images_only_for_your_videos(client, youtube, key):
    get(client)
    m = client.mock
    thumb = m.get("https://i.ytimg.com/vi/newvideo001/mqdefault.jpg").mock(
        return_value=httpx.Response(200, content=b"jpg", headers={"content-type": "image/jpeg"}))
    live = m.get("https://i.ytimg.com/vi/liveliveliv/mqdefault_live.jpg").mock(
        return_value=httpx.Response(200, content=b"jpg", headers={"content-type": "image/jpeg"}))
    pic = m.get("https://yt3.ggpht.com/abc=s88-c-k-c0x00ffffff-no-rj").mock(
        return_value=httpx.Response(200, content=b"png", headers={"content-type": "image/png"}))

    r = client.get("/api/youtube/thumb/newvideo001")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=86400" and thumb.called
    r = client.get("/api/youtube/thumb/liveliveliv")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=120" and live.called
    assert client.get(f"/api/youtube/avatar/{ONE}").status_code == 200 and pic.called

    assert client.get("/api/youtube/thumb/dQw4w9WgXcQ").status_code == 404  # not in your feeds
    assert client.get("/api/youtube/thumb/oldvideo001").status_code == 404  # too old to be shown
    assert client.get(f"/api/youtube/avatar/{TWO}").status_code == 404  # no avatar known
    assert client.get("/api/youtube/avatar/UCnotachannel").status_code == 404
