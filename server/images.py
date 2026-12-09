"""Fetching outside images for the page, which may only load images from this server."""

from __future__ import annotations

import logging

import httpx
from fastapi import HTTPException, Response

log = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 5_000_000


async def proxy_image(http: httpx.AsyncClient, url: str, *, max_age: int) -> Response:
    """The image at `url` as a response. Callers decide which URLs may be fetched; never pass one from a request."""
    try:
        r = await http.get(url, timeout=10)
        r.raise_for_status()
    except Exception as exc:
        log.info("image %s failed: %s", url, exc)
        raise HTTPException(502, "Couldn't fetch the image") from None
    kind = r.headers.get("content-type", "").split(";")[0].strip()
    if not kind.startswith("image/") or kind == "image/svg+xml" or len(r.content) > MAX_IMAGE_BYTES:
        raise HTTPException(502, "Not a usable image")
    return Response(r.content, media_type=kind, headers={"Cache-Control": f"private, max-age={max_age}"})
