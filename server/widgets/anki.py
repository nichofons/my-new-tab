"""Anki cards due today, per deck, from the AnkiConnect add-on in Anki desktop (PLAN.md §4.8).

AnkiWeb has no public API, so this asks the Anki app running on this PC. Reading counts is local and cheap, so
it's done every couple of minutes; syncing with AnkiWeb (so phone reviews count) only every `pollMinutes`, and
never while you're in the middle of reviewing. No AnkiWeb password is stored here: Anki handles the sign-in.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import time
from typing import Any, Optional

import httpx
from pydantic import BaseModel

from .base import Widget, WidgetContext

log = logging.getLogger(__name__)

VERSION = 6  # AnkiConnect API version
SYNC_TIMEOUT = 90  # a sync with AnkiWeb can take a while
READ_TIMEOUT = 10


class AnkiDeck(BaseModel):
    id: int
    name: str
    new: int = 0
    learn: int = 0
    review: int = 0
    due: int = 0  # new + learn + review


class AnkiData(BaseModel):
    decks: list[AnkiDeck]  # in Anki's order
    new: int = 0
    learn: int = 0
    review: int = 0
    due: int = 0
    reviewedToday: Optional[int] = None
    syncedAt: Optional[dt.datetime] = None  # last good sync with AnkiWeb
    syncError: Optional[str] = None  # why the last sync failed, if it did
    syncWaiting: bool = False  # a sync is due but waits because a review is open in Anki
    unknown: list[str] = []  # deck names in config.json that Anki doesn't have
    reviewOrder: list[str] = []  # config.json's anki.reviewOrder: decks to review in this order


class AnkiError(RuntimeError):
    pass


def pick_decks(names: list[str], wanted: Any) -> tuple[list[str], list[str]]:
    """(decks to show, configured names Anki doesn't have).

    "all" means every top-level deck: a parent's counts already include its subdecks, so showing both would count
    cards twice. For the same reason a listed subdeck is dropped when its parent is listed too.
    """
    if wanted == "all" or not isinstance(wanted, list):
        return [n for n in names if "::" not in n], []
    by_lower = {n.lower(): n for n in names}
    chosen: list[str] = []
    unknown: list[str] = []
    for w in wanted:
        n = by_lower.get(w.strip().lower())
        if n is None:
            unknown.append(w)
        elif n not in chosen:
            chosen.append(n)
    chosen = [n for n in chosen if not any(n.startswith(p + "::") for p in chosen)]
    return chosen, unknown


class AnkiWidget(Widget):
    id = "anki"
    ttl = 120
    model = AnkiData
    privacy = "redact"

    def __init__(self) -> None:
        self._last_sync = 0.0  # when a sync was last tried (good or not)
        self._synced_at: Optional[dt.datetime] = None
        self._sync_error: Optional[str] = None
        self.force_sync = False  # set by the "Sync now" button
        self._waiting = False

    def redact(self, data: AnkiData) -> AnkiData:
        """Totals only; deck names can say a lot about you."""
        return data.model_copy(update={"decks": [], "unknown": [], "reviewOrder": []})

    async def call(self, ctx: WidgetContext, action: str, params: Optional[dict] = None, *,
                   timeout: float = READ_TIMEOUT) -> Any:
        body: dict[str, Any] = {"action": action, "version": VERSION}
        if params:
            body["params"] = params
        key = os.environ.get("ANKICONNECT_API_KEY", "").strip()
        if key:
            body["key"] = key
        try:
            r = await ctx.http.post(ctx.config.anki.url, json=body, timeout=timeout)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise AnkiError("Anki isn't running, or AnkiConnect isn't installed") from None
        r.raise_for_status()
        reply = r.json()
        if not isinstance(reply, dict) or "error" not in reply:
            raise AnkiError("That address isn't AnkiConnect")
        if reply["error"]:
            raise AnkiError(f"AnkiConnect: {reply['error']}")
        return reply["result"]

    async def _reviewing(self, ctx: WidgetContext) -> bool:
        """True while a card is on screen in Anki: syncing then would yank you out of the review."""
        try:
            return await self.call(ctx, "guiCurrentCard") is not None
        except AnkiError:
            return False  # "Gui review is not currently active."

    async def _maybe_sync(self, ctx: WidgetContext) -> None:
        cfg = ctx.config.anki
        due = time.time() - self._last_sync >= cfg.pollMinutes * 60
        self._waiting = False
        if not (self.force_sync or (cfg.syncBeforeRead and due)):
            return
        if await self._reviewing(ctx):
            self._waiting = True  # try again on the next read
            return
        self.force_sync = False
        self._last_sync = time.time()
        try:
            await self.call(ctx, "sync", timeout=SYNC_TIMEOUT)
        except AnkiError as exc:
            if "isn't running" in str(exc):
                raise
            log.info("anki sync failed: %s", exc)
            self._sync_error = str(exc).removeprefix("AnkiConnect: ")
        except httpx.TimeoutException:
            self._sync_error = "Sync with AnkiWeb took too long"
        else:
            self._synced_at = dt.datetime.now(dt.timezone.utc)
            self._sync_error = None

    async def fetch(self, ctx: WidgetContext) -> AnkiData:
        await self._maybe_sync(ctx)
        names = list((await self.call(ctx, "deckNamesAndIds")).keys())
        chosen, unknown = pick_decks(names, ctx.config.anki.decks)
        stats: dict[str, dict] = await self.call(ctx, "getDeckStats", {"decks": chosen}) if chosen else {}
        by_name = {s["name"]: s for s in stats.values()}
        decks = []
        for name in chosen:  # Anki leaves out decks it has nothing to say about (e.g. an empty Default)
            s = by_name.get(name)
            if s is None:
                continue
            new, learn, review = int(s.get("new_count", 0)), int(s.get("learn_count", 0)), int(s.get("review_count", 0))
            decks.append(AnkiDeck(id=int(s["deck_id"]), name=name, new=new, learn=learn, review=review,
                                  due=new + learn + review))
        try:
            reviewed = int(await self.call(ctx, "getNumCardsReviewedToday"))
        except (AnkiError, TypeError, ValueError):
            reviewed = None
        return AnkiData(
            decks=decks,
            new=sum(d.new for d in decks), learn=sum(d.learn for d in decks), review=sum(d.review for d in decks),
            due=sum(d.due for d in decks), reviewedToday=reviewed,
            syncedAt=self._synced_at, syncError=self._sync_error, syncWaiting=self._waiting, unknown=unknown,
            reviewOrder=list(ctx.config.anki.reviewOrder),
        )
