import json

import httpx
import pytest

from server.app import WIDGETS
from server.widgets.anki import pick_decks

from conftest import EXT

URL = "http://127.0.0.1:8765"
DECKS = {"Default": 1, "Japanese": 10, "Japanese::Kanji": 11, "Spanish": 20}
STATS = {
    "10": {"deck_id": 10, "name": "Japanese", "new_count": 5, "learn_count": 2, "review_count": 40},
    "11": {"deck_id": 11, "name": "Japanese::Kanji", "new_count": 1, "learn_count": 0, "review_count": 9},
    "20": {"deck_id": 20, "name": "Spanish", "new_count": 0, "learn_count": 1, "review_count": 3},
}


class FakeAnki:
    """AnkiConnect as far as the widget uses it."""

    def __init__(self):
        self.calls: list[dict] = []
        self.reviewing = False
        self.sync_error = None
        self.queue: list[dict] = []  # cards for the reviewer, first = current
        self.answers: list[int] = []
        self.answer_shown = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.calls.append(body)
        action, params = body["action"], body.get("params", {})
        result, error = None, None
        if action == "deckNames":
            result = list(DECKS)
        elif action == "deckNamesAndIds":
            result = DECKS
        elif action == "getDeckStats":
            result = {k: v for k, v in STATS.items() if v["name"] in params["decks"]}
        elif action == "getNumCardsReviewedToday":
            result = 17
        elif action == "guiCurrentCard":
            if self.reviewing and self.queue:
                result = self.queue[0]
            elif self.reviewing:
                result = {"cardId": 1}
            else:
                error = "Gui review is not currently active."
        elif action == "guiDeckReview":
            self.reviewing, result = True, True
        elif action == "guiShowAnswer":
            self.answer_shown, result = True, True
        elif action == "guiAnswerCard":
            result = self.answer_shown
            if result:
                self.answers.append(params["ease"])
                self.queue.pop(0)
                self.answer_shown = False
                self.reviewing = bool(self.queue)
        elif action == "guiPlayAudio":
            result = True
        elif action == "guiDeckBrowser":
            self.reviewing = False
        elif action == "retrieveMediaFile":
            result = "iVBORw0KGgo=" if params["filename"] == "cat.png" else False
        elif action == "sync":
            error = self.sync_error
        elif action == "guiDeckOverview":
            result = True
        else:
            error = "unsupported action"
        return httpx.Response(200, json={"result": result, "error": error})

    def actions(self) -> list[str]:
        return [c["action"] for c in self.calls]


@pytest.fixture
def anki(client):
    w = WIDGETS["anki"]
    w._last_sync, w._synced_at, w._sync_error, w.force_sync, w._waiting = 0.0, None, None, False, False
    fake = FakeAnki()
    client.mock.post(URL).mock(side_effect=fake)
    return fake


def get(client):
    r = client.get("/api/widgets/anki?refresh=true", headers=EXT)
    assert r.status_code == 200
    return r.json()


def test_pick_decks():
    names = list(DECKS)
    assert pick_decks(names, "all") == (["Default", "Japanese", "Spanish"], [])
    assert pick_decks(names, ["spanish", "Japanese::Kanji", "Nope"]) == (["Spanish", "Japanese::Kanji"], ["Nope"])
    # A subdeck is already counted in its parent.
    assert pick_decks(names, ["Japanese::Kanji", "Japanese"]) == (["Japanese"], [])


def test_counts_per_top_level_deck(client, anki):
    body = get(client)
    assert body["error"] is None
    data = body["data"]
    assert [d["name"] for d in data["decks"]] == ["Japanese", "Spanish"]  # empty Default left out by Anki
    assert data["decks"][0] == {"id": 10, "name": "Japanese", "new": 5, "learn": 2, "review": 40, "due": 47}
    assert (data["new"], data["learn"], data["review"], data["due"]) == (5, 3, 43, 51)
    assert data["reviewedToday"] == 17
    assert data["syncedAt"] is not None and data["syncError"] is None
    assert anki.actions()[:2] == ["guiCurrentCard", "sync"]  # synced first, so phone reviews count


def test_sync_only_every_poll_minutes(client, anki):
    get(client)
    get(client)
    assert anki.actions().count("sync") == 1


def test_no_sync_while_reviewing(client, anki):
    anki.reviewing = True
    data = get(client)["data"]
    assert "sync" not in anki.actions()
    assert data["due"] == 51 and data["syncedAt"] is None and data["syncWaiting"] is True
    anki.reviewing = False
    data = get(client)["data"]  # done reviewing: the sync it skipped happens now
    assert data["syncWaiting"] is False and data["syncedAt"] is not None
    assert anki.actions().count("sync") == 1


def test_sync_turned_off(client, anki):
    client.app.state.config.anki.syncBeforeRead = False
    get(client)
    assert "sync" not in anki.actions()


def test_sync_error_still_shows_counts(client, anki):
    anki.sync_error = "auth failed"
    data = get(client)["data"]
    assert data["syncError"] == "auth failed" and data["due"] == 51


def test_anki_closed_is_an_error(client):
    client.mock.post(URL).mock(side_effect=httpx.ConnectError("refused"))
    body = get(client)
    assert body["data"] is None
    assert "isn't running" in body["error"]


def test_chosen_decks_and_unknown_names(client, anki):
    client.app.state.config.anki.decks = ["Japanese::Kanji", "French"]
    data = get(client)["data"]
    assert [d["name"] for d in data["decks"]] == ["Japanese::Kanji"]
    assert data["due"] == 10 and data["unknown"] == ["French"]


def test_api_key_is_sent(client, anki, monkeypatch):
    monkeypatch.setenv("ANKICONNECT_API_KEY", "k123")
    get(client)
    assert all(c.get("key") == "k123" for c in anki.calls)


def test_redacted_in_privacy_mode(client, anki):
    get(client)
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    entry = client.get("/api/widgets/anki", headers=EXT).json()
    assert entry["hidden"] is False and entry["data"]["decks"] == [] and entry["data"]["due"] == 51


def test_sync_now_and_open_deck(client, anki):
    get(client)
    assert client.post("/api/anki/sync", headers=EXT).status_code == 204
    assert anki.actions().count("sync") == 2  # the button syncs even inside pollMinutes

    assert client.post("/api/anki/open", json={"deckId": 20}, headers=EXT).status_code == 204
    assert anki.calls[-1] == {"action": "guiDeckOverview", "version": 6, "params": {"name": "Spanish"}}
    assert client.post("/api/anki/open", json={"deckId": 999}, headers=EXT).status_code == 404


def test_deck_names_for_settings(client, anki):
    assert client.get("/api/anki/decks", headers=EXT).json() == ["Default", "Japanese", "Japanese::Kanji", "Spanish"]


def test_deck_names_when_anki_is_closed(client):
    client.mock.post(URL).mock(side_effect=httpx.ConnectError("refused"))
    r = client.get("/api/anki/decks", headers=EXT)
    assert r.status_code == 502 and "isn't running" in r.json()["detail"]



def card(card_id, word):
    style = "<style>.card { font-size: 44px; }</style>"
    return {
        "cardId": card_id, "deckName": "Japanese", "css": ".card { font-size: 44px; }",
        "question": f"{style}<div onclick=\"steal()\">{word}</div><script>alert(1)</script>",
        "answer": f"{style}<ruby><rb>{word}</rb><rt>ば</rt></ruby>[anki:play:a:0]<img src=\"cat.png\" onerror=\"x()\">",
        "buttons": [1, 2, 3, 4], "nextReviews": ["\u206810\u2069m", "1d", "4d", "9d"], "fields": {}, "template": "Card 1",
    }


def test_review_a_deck_through_ankis_reviewer(client, anki):
    anki.queue = [card(1, "場所"), card(2, "時間")]
    assert client.get("/api/anki/review", headers=EXT).json() == {"card": None}

    first = client.post("/api/anki/review/start", json={"deck": "Japanese"}, headers=EXT).json()["card"]
    assert first["cardId"] == 1 and first["deck"] == "Japanese" and first["nextReviews"][0] == "10m"
    # Cleaned: no scripts, handlers, <style> or audio tags; the CSS comes separately.
    assert first["question"] == "<div>場所</div>"
    assert first["answer"] == '<ruby><rb>場所</rb><rt>ば</rt></ruby><img src="cat.png">'
    assert first["css"] == ".card { font-size: 44px; }"

    nxt = client.post("/api/anki/review/answer", json={"cardId": 1, "ease": 3}, headers=EXT).json()["card"]
    assert nxt["cardId"] == 2 and anki.answers == [3]
    acts = anki.actions()
    assert acts.index("guiShowAnswer") < acts.index("guiAnswerCard")  # Anki needs the answer shown first

    # A stale answer (Anki moved on) is refused, not applied to the wrong card.
    assert client.post("/api/anki/review/answer", json={"cardId": 1, "ease": 1}, headers=EXT).status_code == 409
    assert anki.answers == [3]

    done = client.post("/api/anki/review/answer", json={"cardId": 2, "ease": 1}, headers=EXT).json()
    assert done == {"card": None} and anki.answers == [3, 1]


def test_stop_review_returns_anki_to_its_deck_list(client, anki):
    anki.queue = [card(1, "場所")]
    client.post("/api/anki/review/start", json={"deck": "Japanese"}, headers=EXT)
    assert client.post("/api/anki/review/stop", headers=EXT).status_code == 204
    assert anki.actions()[-1] == "guiDeckBrowser" and anki.reviewing is False


def test_card_images_from_ankis_media_folder(client, anki):
    r = client.get("/api/anki/media/cat.png", headers=EXT)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content.startswith(b"\x89PNG")
    assert client.get("/api/anki/media/missing.png", headers=EXT).status_code == 404
    assert client.get("/api/anki/media/..%5Ccollection.anki2", headers=EXT).status_code == 404
    assert client.get("/api/anki/media/notes.txt", headers=EXT).status_code == 404


def test_no_review_in_privacy_mode(client, anki):
    anki.queue = [card(1, "場所")]
    client.post("/api/privacy", json={"mode": "on"}, headers=EXT)
    assert client.post("/api/anki/review/start", json={"deck": "Japanese"}, headers=EXT).status_code == 423
    assert client.get("/api/anki/review", headers=EXT).status_code == 423
    assert client.get("/api/anki/media/cat.png", headers=EXT).status_code == 423
    assert "guiDeckReview" not in anki.actions()


def test_show_answer_in_anki_so_it_plays_the_readings(client, anki):
    anki.queue = [card(1, "場所"), card(2, "時間")]
    first = client.post("/api/anki/review/start", json={"deck": "Japanese"}, headers=EXT).json()["card"]
    assert first["answerAudio"] is True and first["questionAudio"] is False

    assert client.post("/api/anki/review/show", json={"cardId": 1}, headers=EXT).status_code == 204
    assert anki.answer_shown is True
    assert client.post("/api/anki/review/replay", headers=EXT).status_code == 204
    assert client.post("/api/anki/review/show", json={"cardId": 9}, headers=EXT).status_code == 409

    client.post("/api/anki/review/answer", json={"cardId": 1, "ease": 3}, headers=EXT)
    # Already shown: answering doesn't show it again (which would play the audio a second time).
    assert anki.actions().count("guiShowAnswer") == 1 and anki.answers == [3]
    # The next card wasn't shown first, so answering it shows it.
    client.post("/api/anki/review/answer", json={"cardId": 2, "ease": 3}, headers=EXT)
    assert anki.actions().count("guiShowAnswer") == 2
