"""News extras: marking stories read, and story thumbnails served through this server."""

from __future__ import annotations

import logging
import re

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .widgets.base import WidgetContext
from .widgets.news import image_url, mark_read

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/news", tags=["news"])

MAX_IMAGE_BYTES = 5_000_000
STORY_ID = re.compile(r"^[0-9a-f]{16}$")


class ReadRequest(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=1000)
    read: bool = True


def ctx(request: Request) -> WidgetContext:
    return request.app.state.cache.ctx


@router.post("/read", status_code=204)
async def set_read(body: ReadRequest, request: Request) -> Response:
    """Mark stories read (or unread). Unknown ids are fine: they're forgotten after 90 days."""
    ids = [i for i in body.ids if STORY_ID.match(i)]
    mark_read(ctx(request).db, ids, body.read)
    return Response(status_code=204)


@router.get("/image/{story_id}", responses={200: {"content": {"image/*": {}}}})
async def image(story_id: str, request: Request) -> Response:
    """A story's thumbnail. Only images from feeds we fetched are served, never arbitrary URLs."""
    c = ctx(request)
    url = image_url(c.db, story_id) if STORY_ID.match(story_id) else None
    if not url:
        raise HTTPException(404, "No image for this story")
    try:
        r = await c.http.get(url, timeout=10)
        r.raise_for_status()
    except Exception as exc:
        log.info("news image %s failed: %s", url, exc)
        raise HTTPException(502, "Couldn't fetch the image") from None
    kind = r.headers.get("content-type", "").split(";")[0].strip()
    if not kind.startswith("image/") or kind == "image/svg+xml" or len(r.content) > MAX_IMAGE_BYTES:
        raise HTTPException(502, "Not a usable image")
    # The browser keeps it for a day; a story's image doesn't change.
    return Response(r.content, media_type=kind, headers={"Cache-Control": "private, max-age=86400"})
