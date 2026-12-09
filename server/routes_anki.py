"""Anki actions from the page: sync with AnkiWeb now, and open a deck in Anki desktop."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from .widgets.anki import AnkiError, AnkiWidget

router = APIRouter(prefix="/api/anki", tags=["anki"])


class OpenDeck(BaseModel):
    deckId: int


def _widget(request: Request) -> AnkiWidget:
    return request.app.state.widgets["anki"]


@router.get("/decks")
async def decks(request: Request) -> list[str]:
    """Every deck name in Anki, for picking decks in settings."""
    try:
        names = await _widget(request).call(request.app.state.cache.ctx, "deckNames")
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    return sorted(names, key=str.lower)


@router.post("/sync", status_code=204)
async def sync(request: Request) -> Response:
    """Sync Anki with AnkiWeb now (unless you're mid-review) and refresh the counts. Read them from /api/widgets/anki."""
    w = _widget(request)
    w.force_sync = True
    await request.app.state.cache.refresh(w)
    return Response(status_code=204)


@router.post("/review", status_code=204)
async def review(request: Request) -> Response:
    """Start reviewing in Anki desktop, with the first deck that has cards due (in Anki's deck order)."""
    cache = request.app.state.cache
    row = cache.ctx.db.execute("SELECT value FROM cache WHERE key = 'anki'").fetchone()
    decks = json.loads(row[0])["decks"] if row else []
    name = next((d["name"] for d in decks if d["due"]), None)
    if name is None:
        raise HTTPException(409, "Nothing is due")
    try:
        await _widget(request).call(cache.ctx, "guiDeckReview", {"name": name})
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    return Response(status_code=204)


@router.post("/open", status_code=204)
async def open_deck(body: OpenDeck, request: Request) -> Response:
    """Show one of the decks on the card in Anki desktop."""
    cache = request.app.state.cache
    row = cache.ctx.db.execute("SELECT value FROM cache WHERE key = 'anki'").fetchone()
    decks = json.loads(row[0])["decks"] if row else []
    name = next((d["name"] for d in decks if d["id"] == body.deckId), None)
    if name is None:
        raise HTTPException(404, "Not a deck on the card")
    w = _widget(request)
    try:
        await w.call(cache.ctx, "guiDeckOverview", {"name": name})
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    return Response(status_code=204)
