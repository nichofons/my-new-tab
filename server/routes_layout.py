"""Saving the page layout. The page gets the saved layouts with /api/bootstrap."""

from __future__ import annotations

from fastapi import APIRouter, Path, Request, Response

from . import layout
from .layout import LayoutUpdate

router = APIRouter(prefix="/api/layout", tags=["layout"])

Cols = Path(ge=1, le=layout.MAX_COLUMNS)


@router.put("/{cols}", status_code=204)
async def put_layout(body: LayoutUpdate, request: Request, cols: int = Cols) -> Response:
    """Save the arrangement for one column count, top to bottom."""
    layout.put(request.app.state.cache.ctx.db, cols, body.items)
    request.app.state.bus.publish("layout", {})  # other open tabs pick it up
    return Response(status_code=204)


@router.delete("/{cols}", status_code=204)
async def reset_layout(request: Request, cols: int = Cols) -> Response:
    """Forget one column count's arrangement: cards go back to filling the shortest column."""
    layout.reset(request.app.state.cache.ctx.db, cols)
    request.app.state.bus.publish("layout", {})
    return Response(status_code=204)
