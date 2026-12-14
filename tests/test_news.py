import time

import httpx

from conftest import EXT, FIXTURES
from server.widgets.news import merge, page_image, parse_feed, story_id, thumbnail

NOW = 1796760000  # 2026-12-08, the fixtures' day


def test_parse_rss_with_inline_image():
    stories = parse_feed((FIXTURES / "feed_rss.xml").read_bytes(), "Games")
    assert [s["title"] for s in stories] == ["Newest story & more", "Shared story", "Ancient story"]  # linkless skipped
    first = stories[0]
    assert first["id"] == story_id("https://games.example/?p=3")
    assert first["summary"] == "First paragraph with a link."
    assert first["imageUrl"] == "https://assetsio.gnwcdn.com/pic.jpg?width=480&quality=85"
    assert stories[1]["imageUrl"] is None


def test_parse_media_thumbnail():
    s = parse_feed((FIXTURES / "feed_media.xml").read_bytes(), "PC")[0]
    assert s["imageUrl"] == "https://cdn.mos.cms.futurecdn.net/abc-480-80.jpg"
    assert s["id"] == story_id("abc123")


def test_not_a_feed():
    import pytest

    with pytest.raises(ValueError):
        parse_feed(b"<html><body>Down for maintenance</body></html>", "x")


def test_thumbnail_rules():
    assert thumbnail("https://compote.slate.com/images/a.jpeg?crop=1%2C2") == "https://compote.slate.com/images/a.jpeg?crop=1%2C2&width=480"
    assert thumbnail("https://other.example/a.jpg") == "https://other.example/a.jpg"


def test_page_image():
    page = """<head><meta name="twitter:image" content="https://x.example/t.jpg">
      <meta content="/img/a&amp;b.jpg" property="og:image" /></head>"""
    assert page_image(page, "https://site.example/news/1") == "https://site.example/img/a&b.jpg"
    assert page_image('<meta name="twitter:image" content="https://x.example/t.jpg">', "https://s.example/") \
        == "https://x.example/t.jpg"
    assert page_image("<head><title>none</title></head>", "https://s.example/") is None
    assert page_image('<meta property="og:image" content="data:image/png;base64,x">', "https://s.example/") is None


def test_merge_dedupes_sorts_and_drops_old():
    a = parse_feed((FIXTURES / "feed_rss.xml").read_bytes(), "Games")
    b = parse_feed((FIXTURES / "feed_media.xml").read_bytes(), "PC")
    out = merge([a, b], limit=10, max_age_days=14, now=NOW)
    # "SHARED STORY" (PC) is the same as "Shared story": same headline and link. The newer copy wins.
    assert [(s["title"], s["source"]) for s in out] == [
        ("Newest story & more", "Games"),
        ("Hardware story", "PC"),
        ("SHARED STORY", "PC"),
    ]
    assert len(merge([a, b], limit=2, max_age_days=14, now=NOW)) == 2


def news(client):
    return client.get("/api/bootstrap", headers=EXT).json()["widgets"]["news"]


def test_news_in_bootstrap(client):
    entry = news(client)
    data = entry["data"]
    assert [t["name"] for t in data["tabs"]] == ["Games", "General"]
    assert data["failing"] == ["Automaton"]  # the other feeds still show
    games = data["tabs"][0]["stories"]
    assert games[0]["title"] == "Newest story & more"
    assert games[0]["image"] == f"/api/news/image/{games[0]['id']}"
    assert games[0]["read"] is False
    assert entry["privacy"] == "public"


def test_failing_feed_keeps_last_stories(client):
    news(client)  # one good fetch first
    client.mock.get("https://www.pcgamer.com/rss/").mock(return_value=httpx.Response(500))
    client.get("/api/widgets/news?refresh=true", headers=EXT)
    stories = news(client)["data"]["tabs"][0]["stories"]
    assert "Hardware story" in [s["title"] for s in stories]  # from PC Gamer's last good fetch
    assert set(news(client)["data"]["failing"]) == {"PC Gamer", "Automaton"}


def test_read_state(client):
    sid = news(client)["data"]["tabs"][0]["stories"][0]["id"]
    assert client.post("/api/news/read", json={"ids": [sid]}, headers=EXT).status_code == 204
    assert news(client)["data"]["tabs"][0]["stories"][0]["read"] is True  # no refetch needed
    client.post("/api/news/read", json={"ids": [sid], "read": False}, headers=EXT)
    assert news(client)["data"]["tabs"][0]["stories"][0]["read"] is False
    assert client.post("/api/news/read", json={"ids": []}, headers=EXT).status_code == 422


def test_image_proxy(client):
    story = news(client)["data"]["tabs"][0]["stories"][0]
    client.mock.get("https://assetsio.gnwcdn.com/pic.jpg").mock(
        return_value=httpx.Response(200, content=b"\xff\xd8jpeg", headers={"Content-Type": "image/jpeg"}))
    r = client.get(story["image"])
    assert r.status_code == 200 and r.content == b"\xff\xd8jpeg"
    assert r.headers["content-type"] == "image/jpeg" and "max-age" in r.headers["cache-control"]


def test_image_proxy_refuses_unknown_and_non_images(client):
    news(client)
    assert client.get("/api/news/image/0123456789abcdef").status_code == 404
    assert client.get("/api/news/image/..%2F..%2Fetc").status_code == 404
    story = news(client)["data"]["tabs"][0]["stories"][0]
    client.mock.get("https://assetsio.gnwcdn.com/pic.jpg").mock(
        return_value=httpx.Response(200, content=b"<html>", headers={"Content-Type": "text/html"}))
    assert client.get(story["image"]).status_code == 502


def test_news_stays_visible_in_privacy_mode(client):
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    entry = news(client)
    assert entry["hidden"] is False and entry["data"]["tabs"]


def test_missing_feed_images_come_from_the_article_page(client):
    shared = parse_feed((FIXTURES / "feed_rss.xml").read_bytes(), "Games")[1]
    assert shared["imageUrl"] is None
    page = client.mock.get("https://www.games.example/shared?utm=x").mock(return_value=httpx.Response(
        200, headers={"Content-Type": "text/html; charset=utf-8"},
        text='<html><head><meta property="og:image" content="https://img.games.example/shared.jpg"></head>'))
    pic = client.mock.get("https://img.games.example/shared.jpg").mock(
        return_value=httpx.Response(200, content=b"jpg", headers={"Content-Type": "image/jpeg"}))
    client.get("/api/widgets/news?refresh=true", headers=EXT)
    assert client.get(f"/api/news/image/{shared['id']}").status_code == 200 and pic.called
    # Each article page is read once; the next fetch remembers what it found.
    calls = page.call_count
    client.get("/api/widgets/news?refresh=true", headers=EXT)
    assert page.call_count == calls
    assert client.get(f"/api/news/image/{shared['id']}").status_code == 200
