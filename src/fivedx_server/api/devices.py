"""Device status and registry management."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from ..context import ServerContext
from ..protocol import DEVICE_ID_PATTERN, new_id
from ..security import Role
from .deps import CurrentUser, client_ip, get_ctx, require

router = APIRouter(prefix="/api/v1/devices", tags=["devices"])


class DeviceUpdate(BaseModel):
    enabled: bool | None = None
    label: str | None = Field(default=None, max_length=128)


@router.get("")
def device_status(
    _: CurrentUser = Depends(require(Role.VIEWER)), ctx: ServerContext = Depends(get_ctx)
) -> dict[str, Any]:
    return ctx.devices.snapshot()


@router.get("/registry")
def device_registry(
    _: CurrentUser = Depends(require(Role.TECHNICIAN)), ctx: ServerContext = Depends(get_ctx)
) -> list[dict[str, Any]]:
    return ctx.devices.list_registry()


@router.patch("/{device_id}")
async def update_device(
    device_id: str,
    body: DeviceUpdate,
    request: Request,
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    if not ctx.devices.update_device(device_id, enabled=body.enabled, label=body.label):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "device not registered")
    if body.enabled is False:
        sess = ctx.devices.sessions.get(device_id)
        if sess is not None:
            ctx.devices.remove(sess)
            try:
                await sess.ws.close(code=4403)
            except Exception:  # noqa: BLE001
                pass
    ctx.audit.record(
        request_id=new_id(),
        user=user.username,
        action="DEVICE_UPDATE",
        result="ok",
        detail=f"{device_id}: {body.model_dump(exclude_none=True)}",
        source=client_ip(request),
    )
    return {"device_id": device_id, **body.model_dump(exclude_none=True)}


@router.delete("/{device_id}")
def forget_device(
    device_id: str,
    request: Request,
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, str]:
    if not ctx.devices.forget_device(device_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "device not registered")
    ctx.audit.record(
        request_id=new_id(),
        user=user.username,
        action="DEVICE_FORGET",
        result="ok",
        detail=device_id,
        source=client_ip(request),
    )
    return {"result": "ok"}


@router.get("/{device_id}/key")
def device_key(
    device_id: str,
    request: Request,
    user: CurrentUser = Depends(require(Role.ADMIN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, str]:
    import re

    if not re.match(DEVICE_ID_PATTERN, device_id):
        raise HTTPException(422, "invalid device id")
    ctx.audit.record(
        request_id=new_id(),
        user=user.username,
        action="DEVICE_KEY_VIEW",
        result="ok",
        detail=device_id,
        source=client_ip(request),
    )
    return {"device_id": device_id, "device_key": ctx.secrets.device_key(device_id)}
