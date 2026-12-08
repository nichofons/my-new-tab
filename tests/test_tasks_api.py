from conftest import EXT


def test_quick_add_parses_and_saves(client):
    r = client.post("/api/tasks/quick", json={"text": "dentist tomorrow 3pm !1"}, headers=EXT)
    assert r.status_code == 201
    t = r.json()
    assert (t["title"], t["dueTime"], t["priority"], t["list"]) == ("dentist", "15:00:00", 1, "local")
    assert t["due"]  # tomorrow, in the configured zone

    listed = client.get("/api/tasks", headers=EXT).json()
    assert [x["title"] for x in listed["tasks"]] == ["dentist"]
    assert listed["today"]


def test_parse_preview_saves_nothing(client):
    p = client.get("/api/tasks/parse", params={"text": "water plants every friday"}, headers=EXT).json()
    assert (p["title"], p["repeat"]) == ("water plants", "weekly")
    assert client.get("/api/tasks", headers=EXT).json()["tasks"] == []


def test_create_update_complete_delete(client):
    t = client.post("/api/tasks", json={"title": "laundry"}, headers=EXT).json()
    tid = t["id"]

    u = client.patch(f"/api/tasks/{tid}", json={"due": "2030-01-02", "dueTime": "09:30"}, headers=EXT).json()
    assert (u["due"], u["dueTime"]) == ("2030-01-02", "09:30:00")

    c = client.post(f"/api/tasks/{tid}/complete", json={"done": True}, headers=EXT).json()
    assert c["task"]["done"] is True and c["next"] is None
    # Ticked today, so it stays in the list (shown as done) until tomorrow.
    assert client.get("/api/tasks", headers=EXT).json()["tasks"][0]["done"] is True

    assert client.delete(f"/api/tasks/{tid}", headers=EXT).status_code == 204
    assert client.get("/api/tasks", headers=EXT).json()["tasks"] == []
    assert client.delete(f"/api/tasks/{tid}", headers=EXT).status_code == 404


def test_completing_a_repeat_returns_the_next(client):
    t = client.post("/api/tasks/quick", json={"text": "vitamins every day"}, headers=EXT).json()
    c = client.post(f"/api/tasks/{t['id']}/complete", json={"done": True}, headers=EXT).json()
    assert c["next"]["title"] == "vitamins" and c["next"]["due"] > t["due"]


def test_validation(client):
    assert client.post("/api/tasks", json={"title": ""}, headers=EXT).status_code == 422
    assert client.post("/api/tasks", json={"title": "x", "priority": 7}, headers=EXT).status_code == 422
    assert client.patch("/api/tasks/9999", json={"title": "x"}, headers=EXT).status_code == 404


def test_tasks_are_in_bootstrap_and_fresh(client):
    client.post("/api/tasks/quick", json={"text": "first"}, headers=EXT)
    assert len(client.get("/api/bootstrap", headers=EXT).json()["widgets"]["tasks"]["data"]["tasks"]) == 1
    client.post("/api/tasks/quick", json={"text": "second"}, headers=EXT)
    # No caching delay: the new task shows up immediately.
    assert len(client.get("/api/bootstrap", headers=EXT).json()["widgets"]["tasks"]["data"]["tasks"]) == 2


def test_privacy_mode_locks_tasks(client):
    client.post("/api/tasks/quick", json={"text": "see therapist thursday"}, headers=EXT)
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)

    for method, url, body in [
        ("get", "/api/tasks", None),
        ("get", "/api/tasks/parse?text=x", None),
        ("post", "/api/tasks/quick", {"text": "x"}),
        ("patch", "/api/tasks/1", {"title": "x"}),
        ("post", "/api/tasks/1/complete", {"done": True}),
        ("delete", "/api/tasks/1", None),
    ]:
        r = client.request(method, url, json=body, headers=EXT)
        assert r.status_code == 423, (method, url)

    boot = client.get("/api/bootstrap", headers=EXT).json()
    assert boot["widgets"]["tasks"]["hidden"] is True
    assert "therapist" not in str(boot)


def test_task_changes_are_announced(client):
    bus = client.app.state.bus
    q = bus.subscribe()
    client.post("/api/tasks/quick", json={"text": "announce me"}, headers=EXT)
    event, payload = q.get_nowait()
    assert event == "tasks" and payload == {"changed": True}  # no task data in the event
    bus.unsubscribe(q)


def test_web_pages_cannot_touch_tasks(client):
    r = client.post("/api/tasks/quick", json={"text": "x"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
