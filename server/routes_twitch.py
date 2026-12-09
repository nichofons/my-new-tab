"""Twitch images through this server: live thumbnails and channel avatars, only for your channels."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response

from .images import proxy_image
from .widgets.twitch import LOGIN, THUMB_URL, avatar_url, channel_logins

router = APIRouter(prefix="/api/twitch", tags=["twitch"])


def known(request: Request, login: str) -> str:
    login = login.lower()
    if not LOGIN.match(login) or login not in channel_logins(request.app.state.config.twitch.channels)[0]:
        raise HTTPException(404, "Not one of your channels")
    return login


@router.get("/thumb/{login}", responses={200: {"content": {"image/*": {}}}})
async def thumb(login: str, request: Request) -> Response:
    """A live channel's preview frame. Twitch updates it every few minutes."""
    login = known(request, login)
    return await proxy_image(request.app.state.cache.ctx.http, THUMB_URL.format(login=login), max_age=120)


@router.get("/avatar/{login}", responses={200: {"content": {"image/*": {}}}})
async def avatar(login: str, request: Request) -> Response:
    login = known(request, login)
    url = avatar_url(request.app.state.cache.ctx.db, login)
    if not url:
        raise HTTPException(404, "No avatar for this channel")
    return await proxy_image(request.app.state.cache.ctx.http, url, max_age=86400)
