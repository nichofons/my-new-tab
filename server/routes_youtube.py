"""YouTube images through this server: video thumbnails and channel avatars, only for your channels' videos."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response

from .images import proxy_image
from .widgets.youtube import CHANNEL_ID, LIVE_THUMB_URL, THUMB_URL, VIDEO_ID, avatar_url, video_ids

router = APIRouter(prefix="/api/youtube", tags=["youtube"])


@router.get("/thumb/{video_id}", responses={200: {"content": {"image/*": {}}}})
async def thumb(video_id: str, request: Request) -> Response:
    """A video's thumbnail. Live streams get the frame YouTube keeps refreshing."""
    status = video_ids(request.app.state.cache.ctx.db).get(video_id) if VIDEO_ID.match(video_id) else None
    if status is None:
        raise HTTPException(404, "Not one of your channels' videos")
    live = status == "live"
    url = (LIVE_THUMB_URL if live else THUMB_URL).format(id=video_id)
    return await proxy_image(request.app.state.cache.ctx.http, url, max_age=120 if live else 86400)


@router.get("/avatar/{channel_id}", responses={200: {"content": {"image/*": {}}}})
async def avatar(channel_id: str, request: Request) -> Response:
    url = avatar_url(request.app.state.cache.ctx.db, channel_id) if CHANNEL_ID.match(channel_id) else None
    if not url:
        raise HTTPException(404, "Not one of your channels")
    return await proxy_image(request.app.state.cache.ctx.http, url, max_age=86400)
