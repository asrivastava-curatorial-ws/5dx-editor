"""Playback commands (PLAY, PAUSE, RESUME, STOP, RESTART, SYNC, BLACK_SCREEN)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from ..context import ServerContext
from ..security import Role
from ..show import ACTIONS
from .deps import CurrentUser, client_ip, get_ctx, require

router = APIRouter(prefix="/api/v1/playback", tags=["playback"])


class CommandBody(BaseModel):
    programme_id: int | None = Field(default=None, ge=1)
    enabled: bool | None = None


@router.get("/state")
def playback_state(
    _: CurrentUser = Depends(require(Role.VIEWER)), ctx: ServerContext = Depends(get_ctx)
) -> dict[str, Any]:
    return ctx.show.snapshot()


@router.post("/{action}")
async def command(
    action: str,
    request: Request,
    body: CommandBody | None = None,
    user: CurrentUser = Depends(require(Role.OPERATOR)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    name = action.upper().replace("-", "_")
    if name == "SYNC_ALL":
        name = "SYNC"
    if name not in ACTIONS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown playback action {action}")
    body = body or CommandBody()
    result = await ctx.show.execute(
        name, user.username, programme_id=body.programme_id, enabled=body.enabled, source=client_ip(request)
    )
    if result.result == "rejected":
        raise HTTPException(status.HTTP_409_CONFLICT, result.to_dict())
    if result.result == "error":
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, result.to_dict())
    return result.to_dict()
