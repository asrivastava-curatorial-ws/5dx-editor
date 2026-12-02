"""Health, master time, system information, audit log, protocol schema, content download."""

from __future__ import annotations

import re
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse

from .. import PRODUCT_NAME, __version__
from ..context import ServerContext
from ..protocol import PROTOCOL_ID, PROTOCOL_VERSION, protocol_json_schema
from ..security import Role
from .deps import CurrentUser, bearer_token, get_ctx, require, user_for_token

router = APIRouter(tags=["system"])
_SHA = re.compile(r"^[0-9a-f]{64}$")


@router.get("/api/v1/health")
def health(ctx: ServerContext = Depends(get_ctx)) -> dict[str, Any]:
    ok = True
    try:
        ctx.db.schema_version()
    except Exception:  # noqa: BLE001
        ok = False
    return {
        "status": "ok" if ok else "degraded",
        "product": PRODUCT_NAME,
        "version": __version__,
        "protocol": PROTOCOL_ID,
        "uptime_s": round(time.monotonic() - ctx.started_monotonic, 1),
        "devices_connected": len(ctx.devices.active()),
    }


@router.get("/api/v1/time")
def master_time(ctx: ServerContext = Depends(get_ctx)) -> dict[str, Any]:
    return {"master_time": ctx.clock.now(), "protocol": PROTOCOL_ID}


@router.get("/api/v1/protocol/schema")
def schema() -> dict[str, Any]:
    return protocol_json_schema()


@router.get("/api/v1/system")
def system_info(
    _: CurrentUser = Depends(require(Role.VIEWER)), ctx: ServerContext = Depends(get_ctx)
) -> dict[str, Any]:
    cfg = ctx.cfg
    return {
        "product": PRODUCT_NAME,
        "version": __version__,
        "protocol": {"id": PROTOCOL_ID, "version": PROTOCOL_VERSION},
        "master_time": ctx.clock.now(),
        "uptime_s": round(time.monotonic() - ctx.started_monotonic, 1),
        "database_schema": ctx.db.schema_version(),
        "data_dir": str(cfg.data_path),
        "config_file": cfg.source_path or "(defaults)",
        "storage": {"content_bytes": ctx.store.usage_bytes(), "free_bytes": ctx.store.free_bytes()},
        "devices": {
            "expected_vr_players": cfg.devices.expected_vr_players,
            "expected_platforms": cfg.devices.expected_platforms,
            "heartbeat_interval_s": cfg.devices.heartbeat_interval_s,
            "offline_timeout_s": cfg.devices.offline_timeout_s,
        },
        "playback": {
            "start_lead_s": cfg.playback.start_lead_s,
            "prepare_timeout_s": cfg.playback.prepare_timeout_s,
            "start_policy": cfg.playback.start_policy,
            "transition_gap_s": cfg.playback.transition_gap_s,
        },
    }


@router.get("/api/v1/audit")
def audit_log(
    limit: int = 100,
    offset: int = 0,
    action: str | None = None,
    user: str | None = None,
    _: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    total, rows = ctx.audit.query(limit=max(1, min(limit, 1000)), offset=max(0, offset), action=action, user=user)
    return {"total": total, "entries": rows}


@router.get("/content/v1/{kind}/{sha256}")
def download(kind: str, sha256: str, request: Request, ctx: ServerContext = Depends(get_ctx)) -> FileResponse:
    """Content distribution for devices (content token) and staff (TECHNICIAN+). Supports HTTP Range."""
    token = bearer_token(request) or request.query_params.get("token")
    if token is None or not (
        ctx.devices.content_token_device(token)
        or ((u := user_for_token(ctx, token)) is not None and u.role >= Role.TECHNICIAN)
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "valid device content token required")
    if not _SHA.match(sha256):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "bad content id")
    if kind == "video":
        path = ctx.store.find_video(sha256)
        media_type = "application/octet-stream"
    elif kind == "motion":
        path = ctx.store.motion_path(sha256)
        media_type = "application/x-5dx-motion"
    else:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown content kind")
    if path is None or not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "content not found")
    return FileResponse(
        path,
        media_type=media_type,
        headers={"ETag": f'"{sha256}"', "Cache-Control": "no-store", "X-Content-SHA256": sha256},
    )
