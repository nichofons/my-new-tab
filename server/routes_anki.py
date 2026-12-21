"""Anki actions from the page: sync with AnkiWeb now, open a deck in Anki desktop, and review cards.

Reviewing drives Anki desktop's own reviewer through AnkiConnect (guiDeckReview, guiCurrentCard, guiAnswerCard), so
Anki's scheduler picks the cards and records the answers exactly as if you'd reviewed in Anki. Card HTML is cleaned
here before it reaches the page: no scripts, no event handlers. Review is refused while privacy mode is on.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import mimetypes
import re
from typing import Optional

import nh3
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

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


# ----- reviewing -----

class ReviewCard(BaseModel):
    cardId: int
    deck: str
    question: str  # cleaned HTML; images point at media file names (the page loads them from /api/anki/media)
    answer: str
    css: str  # the note type's styling, for the card's own shadow DOM
    buttons: list[int]  # the answer buttons Anki offers, 1 (Again) to 4 (Easy)
    nextReviews: list[str]  # the interval after each button, e.g. "10m", "4d"
    questionAudio: bool = False  # the side has audio: Anki plays it (the page can ask for a replay)
    answerAudio: bool = False


class ReviewState(BaseModel):
    card: Optional[ReviewCard] = None  # None: Anki isn't reviewing (or the deck is finished)


class StartReview(BaseModel):
    deck: str = Field(min_length=1, max_length=300)


class Answer(BaseModel):
    cardId: int
    ease: int = Field(ge=1, le=4)


_TAGS = nh3.ALLOWED_TAGS | {"ruby", "rb", "rt", "rp", "font", "details", "summary", "center", "big", "small"}
_ATTRS = {tag: set(attrs) | {"style", "class", "lang", "title"} for tag, attrs in nh3.ALLOWED_ATTRIBUTES.items()}
for _tag in _TAGS:
    _ATTRS.setdefault(_tag, set()).update({"style", "class", "lang", "title"})
_ATTRS["font"] |= {"color", "size", "face"}
_ATTRS["img"] |= {"src", "alt", "width", "height"}
_PLAY = re.compile(r"\[(?:anki:play:[aq]:\d+|sound:[^\]]*)\]")  # audio tags: Anki itself plays the audio
_BIDI = str.maketrans("", "", "\u2066\u2067\u2068\u2069")


def clean_card_html(html: str) -> str:
    """The card's HTML without its <style> (sent separately), scripts, event handlers or audio tags."""
    html = _PLAY.sub("", html)
    return nh3.clean(html, tags=_TAGS, clean_content_tags={"script", "style"}, attributes=_ATTRS,
                     url_schemes={"http", "https", "data"}, link_rel="noopener noreferrer")


def unlocked(request: Request) -> None:
    if request.app.state.privacy.active_for(request):
        raise HTTPException(423, "Anki review is hidden while privacy mode is on")


async def _current(request: Request) -> ReviewState:
    w = _widget(request)
    try:
        c = await w.call(request.app.state.cache.ctx, "guiCurrentCard")
    except AnkiError as exc:
        if "not currently active" in str(exc).lower():
            return ReviewState()
        raise HTTPException(502, str(exc)) from None
    if not c:
        return ReviewState()
    q, a = c.get("question", ""), c.get("answer", "")
    return ReviewState(card=ReviewCard(
        cardId=c["cardId"], deck=c.get("deckName", ""),
        question=clean_card_html(c.get("question", "")), answer=clean_card_html(c.get("answer", "")),
        css=c.get("css", ""), buttons=list(c.get("buttons") or [1, 2, 3, 4]),
        nextReviews=[str(n).translate(_BIDI) for n in c.get("nextReviews") or []],
        questionAudio=bool(_PLAY.search(q)), answerAudio=bool(_PLAY.search(a)),
    ))


@router.get("/review")
async def review(request: Request) -> ReviewState:
    """The card Anki desktop is reviewing now, if any."""
    unlocked(request)
    return await _current(request)


@router.post("/review/start")
async def start_review(body: StartReview, request: Request) -> ReviewState:
    """Start reviewing a deck in Anki desktop, and return its first card."""
    unlocked(request)
    try:
        await _widget(request).call(request.app.state.cache.ctx, "guiDeckReview", {"name": body.deck})
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    return await _current(request)


@router.post("/review/answer")
async def answer(body: Answer, request: Request) -> ReviewState:
    """Answer the current card (1 Again … 4 Easy) and return the next one.

    Refused (409) if Anki has moved on to another card meanwhile, say because you answered it in Anki itself.
    """
    unlocked(request)
    now = await _current(request)
    if now.card is None or now.card.cardId != body.cardId:
        raise HTTPException(409, "Anki is showing a different card now")
    w, ctx = _widget(request), request.app.state.cache.ctx
    try:
        if getattr(request.app.state, "anki_answer_shown", None) != body.cardId:
            await w.call(ctx, "guiShowAnswer")  # Anki only accepts an answer once the answer side is shown
        ok = await w.call(ctx, "guiAnswerCard", {"ease": body.ease})
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    if not ok:
        raise HTTPException(409, "Anki didn't take that answer")
    # The counts on the card changed: refresh them in the background (the next card doesn't wait for it).
    st = request.app.state
    task = asyncio.create_task(st.cache.refresh(w, again=True))
    st.background.add(task)
    task.add_done_callback(st.background.discard)
    return await _current(request)


class CardRef(BaseModel):
    cardId: int


@router.post("/review/show", status_code=204)
async def show_answer(body: CardRef, request: Request) -> Response:
    """Show the answer in Anki too, so Anki plays its audio (the readings) as it would in a normal review."""
    unlocked(request)
    now = await _current(request)
    if now.card is None or now.card.cardId != body.cardId:
        raise HTTPException(409, "Anki is showing a different card now")
    try:
        await _widget(request).call(request.app.state.cache.ctx, "guiShowAnswer")
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    request.app.state.anki_answer_shown = body.cardId  # answering won't show it (and play it) again
    return Response(status_code=204)


@router.post("/review/replay", status_code=204)
async def replay(request: Request) -> Response:
    """Play the audio on the side Anki is showing again."""
    unlocked(request)
    try:
        await _widget(request).call(request.app.state.cache.ctx, "guiPlayAudio")
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    return Response(status_code=204)


@router.post("/review/stop", status_code=204)
async def stop_review(request: Request) -> Response:
    """Leave the reviewer in Anki desktop (back to its deck list), so syncing can carry on."""
    try:
        await _widget(request).call(request.app.state.cache.ctx, "guiDeckBrowser")
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    return Response(status_code=204)


_MEDIA_NAME = re.compile(r"^[^/\\:*?\"<>|]+$")


@router.get("/media/{name}", responses={200: {"content": {"image/*": {}}}, 404: {}})
async def media(name: str, request: Request) -> Response:
    """A file from Anki's media folder (card images), by name."""
    unlocked(request)
    if not _MEDIA_NAME.match(name) or name.startswith(".") or ".." in name:
        raise HTTPException(404)
    try:
        data = await _widget(request).call(request.app.state.cache.ctx, "retrieveMediaFile", {"filename": name})
    except AnkiError as exc:
        raise HTTPException(502, str(exc)) from None
    if not data:
        raise HTTPException(404)
    try:
        body = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(502, "Anki sent a broken file") from None
    kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if not kind.startswith("image/"):
        raise HTTPException(404)  # images only: the card shows no audio or video
    return Response(body, media_type=kind, headers={"Cache-Control": "private, max-age=86400"})
