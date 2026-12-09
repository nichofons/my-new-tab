from server.config import PORT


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


def test_bootstrap_sends_search_settings(client):
    body = client.get("/api/bootstrap", headers={"Origin": "moz-extension://abc-123"}).json()
    assert body["search"] == {"engine": "google", "bangs": {}}


def test_search_bangs_are_checked():
    import pytest
    from pydantic import ValidationError

    from server.config import SearchConfig

    cfg = SearchConfig(bangs={" !JP ": " https://jisho.org/search/%s "})
    assert cfg.bangs == {"jp": "https://jisho.org/search/%s"}
    with pytest.raises(ValidationError):
        SearchConfig(bangs={"a b": "https://example.com"})
    with pytest.raises(ValidationError):
        SearchConfig(bangs={"x": "javascript:alert(1)"})
    with pytest.raises(ValidationError):
        SearchConfig(engine="altavista")
