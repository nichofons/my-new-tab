from conftest import EXT


def boot(client):
    return client.get("/api/bootstrap", headers=EXT).json()


def test_empty_by_default(client):
    assert boot(client)["layout"] == {}


def test_save_per_column_count(client):
    items = [{"id": "weather", "col": 0, "span": 2}, {"id": "tasks", "col": 2}, {"id": "news"}]
    assert client.put("/api/layout/3", json={"items": items}, headers=EXT).status_code == 204
    assert client.put("/api/layout/5", json={"items": [{"id": "news", "col": 4}]}, headers=EXT).status_code == 204
    layout = boot(client)["layout"]
    assert layout["3"] == [{"id": "weather", "col": 0, "span": 2}, {"id": "tasks", "col": 2, "span": 1},
                           {"id": "news", "col": None, "span": 1}]
    assert layout["5"] == [{"id": "news", "col": 4, "span": 1}]

    assert client.delete("/api/layout/3", headers=EXT).status_code == 204
    assert list(boot(client)["layout"]) == ["5"]


def test_cleaned_up_on_save(client):
    items = [{"id": "weather", "col": 2, "span": 3}, {"id": "weather", "col": 0}, {"id": "tasks", "col": 1, "span": 2}]
    client.put("/api/layout/2", json={"items": items}, headers=EXT)
    # Repeats dropped; spans and columns made to fit two columns.
    assert boot(client)["layout"]["2"] == [{"id": "weather", "col": 0, "span": 2}, {"id": "tasks", "col": 0, "span": 2}]


def test_bad_requests(client):
    assert client.put("/api/layout/0", json={"items": []}, headers=EXT).status_code == 422
    assert client.put("/api/layout/3", json={"items": [{"id": "x", "span": 4}]}, headers=EXT).status_code == 422
    assert client.put("/api/layout/3", json={"items": [{"id": "x"}]},
                      headers={"Origin": "https://evil.example"}).status_code == 403


def test_layout_event_is_published(client):
    queue = client.app.state.bus.subscribe()
    client.put("/api/layout/3", json={"items": []}, headers=EXT)
    assert queue.get_nowait()[0] == "layout"


def test_hidden_bookmark_groups_stay_private(client):
    # config.example.json: only some bookmark groups are shown while streaming.
    groups = [g.group for g in client.app.state.config.bookmarks]
    shown = [g.group for g in client.app.state.config.bookmarks if g.safeOnStream]
    assert shown and len(shown) < len(groups)
    items = [{"id": f"bookmarks:{g}"} for g in groups] + [{"id": "weather"}]
    client.put("/api/layout/3", json={"items": items}, headers=EXT)

    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    ids = [i["id"] for i in boot(client)["layout"]["3"]]
    assert ids == [f"bookmarks:{g}" for g in shown] + ["weather"]

    # Rearranging while streaming keeps the groups the page couldn't see.
    client.put("/api/layout/3", json={"items": [{"id": "weather"}]}, headers=EXT)
    client.post("/api/privacy", json={"mode": "auto"}, headers=EXT)
    ids = [i["id"] for i in boot(client)["layout"]["3"]]
    assert ids[0] == "weather" and sorted(ids[1:]) == sorted(f"bookmarks:{g}" for g in groups)
