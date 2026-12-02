"""Programme management: create, edit, upload, validate, publish, delete."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..content import (
    UploadError,
    container_for,
    inspect_staged_motion,
    probe_staged_video,
    report_json,
    validate_programme,
)
from ..context import ServerContext
from ..db import Programme, utcnow
from ..media_probe import ProbeError
from ..protocol import Projection, StereoMode, TimelineState, new_id
from ..security import Role
from .deps import CurrentUser, client_ip, get_ctx, require

router = APIRouter(prefix="/api/v1/programmes", tags=["programmes"])


class ProgrammeCreate(BaseModel):
    programme_id: int | None = Field(default=None, ge=1, le=9999)
    name: str = Field(min_length=1, max_length=128)
    description: str = Field(default="", max_length=2000)
    projection: Projection = Projection.DEG360
    stereo: StereoMode = StereoMode.MONO
    loop: bool = True


class ProgrammeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=2000)
    projection: Projection | None = None
    stereo: StereoMode | None = None
    loop: bool | None = None


def _get(s: Any, programme_id: int) -> Programme:
    prog = s.get(Programme, programme_id)
    if prog is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"programme {programme_id} not found")
    return prog


def _in_use(ctx: ServerContext, programme_id: int) -> bool:
    tl = ctx.show.timeline
    return tl.programme_id == programme_id and tl.state in (
        TimelineState.PLAYING,
        TimelineState.PAUSED,
        TimelineState.PREPARING,
    )


def _invalidate(prog: Programme) -> None:
    prog.revision += 1
    prog.validation_status = "unknown"
    prog.validation_report = "[]"
    prog.validated_at = None
    prog.updated_at = utcnow()


def _audit(
    ctx: ServerContext, user: CurrentUser, action: str, pid: int, result: str, detail: str, request: Request
) -> None:
    ctx.audit.record(
        request_id=new_id(),
        user=user.username,
        action=action,
        programme_id=pid,
        result=result,
        detail=detail,
        source=client_ip(request),
    )


@router.get("")
def list_programmes(
    published: bool | None = None,
    _: CurrentUser = Depends(require(Role.VIEWER)),
    ctx: ServerContext = Depends(get_ctx),
) -> list[dict[str, Any]]:
    with ctx.db.session() as s:
        stmt = select(Programme).order_by(Programme.id)
        if published is not None:
            stmt = stmt.where(Programme.published.is_(published))
        return [p.to_dict() for p in s.scalars(stmt)]


@router.get("/{programme_id}")
def get_programme(
    programme_id: int, _: CurrentUser = Depends(require(Role.VIEWER)), ctx: ServerContext = Depends(get_ctx)
) -> dict[str, Any]:
    with ctx.db.session() as s:
        return _get(s, programme_id).to_dict()


@router.post("", status_code=201)
def create_programme(
    body: ProgrammeCreate,
    request: Request,
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    with ctx.db.session() as s:
        pid = body.programme_id
        if pid is None:
            pid = (s.scalar(select(func.max(Programme.id))) or 0) + 1
        elif s.get(Programme, pid) is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, f"programme {pid} already exists")
        prog = Programme(
            id=pid,
            name=body.name,
            description=body.description,
            projection=body.projection.value,
            stereo=body.stereo.value,
            loop=body.loop,
        )
        s.add(prog)
        s.flush()
        result = prog.to_dict()
    _audit(ctx, user, "PROGRAMME_CREATE", pid, "ok", body.name, request)
    return result


@router.patch("/{programme_id}")
def update_programme(
    programme_id: int,
    body: ProgrammeUpdate,
    request: Request,
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "no changes")
    if _in_use(ctx, programme_id) and ({"projection", "stereo", "loop"} & changes.keys()):
        raise HTTPException(status.HTTP_409_CONFLICT, "programme is in use; stop playback before changing its format")
    with ctx.db.session() as s:
        prog = _get(s, programme_id)
        unpublished = False
        for key, value in changes.items():
            setattr(prog, key, value.value if hasattr(value, "value") else value)
        if {"projection", "stereo", "loop"} & changes.keys():
            _invalidate(prog)
            if prog.published:
                prog.published = False
                unpublished = True
        else:
            prog.updated_at = utcnow()
        result = prog.to_dict()
    detail = ", ".join(f"{k}={v}" for k, v in changes.items())
    _audit(
        ctx, user, "PROGRAMME_UPDATE", programme_id, "ok", detail + ("; unpublished" if unpublished else ""), request
    )
    return result


@router.delete("/{programme_id}")
async def delete_programme(
    programme_id: int,
    request: Request,
    user: CurrentUser = Depends(require(Role.ADMIN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, str]:
    if _in_use(ctx, programme_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "programme is in use; stop playback first")
    with ctx.db.session() as s:
        prog = _get(s, programme_id)
        was_published = prog.published
        s.delete(prog)
    _collect_garbage(ctx)
    if was_published:
        await ctx.show.send_manifest()
    _audit(ctx, user, "PROGRAMME_DELETE", programme_id, "ok", "", request)
    return {"result": "ok"}


def _collect_garbage(ctx: ServerContext) -> None:
    with ctx.db.session() as s:
        refs: set[str] = set()
        for p in s.scalars(select(Programme)):
            if p.video_sha256:
                refs.add(p.video_sha256)
            if p.motion_sha256:
                refs.add(p.motion_sha256)
    ctx.store.garbage_collect(refs)


@router.put("/{programme_id}/video")
async def upload_video(
    programme_id: int,
    request: Request,
    filename: str = Query(min_length=1, max_length=255),
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    if _in_use(ctx, programme_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "programme is in use; stop playback before replacing content")
    try:
        container = container_for(filename)
    except ProbeError as exc:
        raise HTTPException(415, str(exc)) from exc
    with ctx.db.session() as s:
        _get(s, programme_id)
    try:
        staged = await ctx.store.receive(request.stream(), ctx.cfg.content.max_upload_mb * 1024 * 1024)
    except UploadError as exc:
        raise HTTPException(413, str(exc)) from exc
    try:
        info = probe_staged_video(staged, filename)
    except UploadError as exc:
        ctx.store.discard(staged)
        _audit(ctx, user, "VIDEO_UPLOAD", programme_id, "rejected", str(exc), request)
        raise HTTPException(422, str(exc)) from exc
    ctx.store.commit(staged, ctx.store.video_path(staged.sha256, container))
    with ctx.db.session() as s:
        prog = _get(s, programme_id)
        prog.video_sha256 = staged.sha256
        prog.video_filename = filename
        prog.video_size = staged.size
        prog.video_version += 1
        prog.video_duration_s = info.duration_s
        prog.video_width = info.width
        prog.video_height = info.height
        prog.video_frame_rate = info.frame_rate
        prog.video_container = container
        was_published = prog.published
        prog.published = False
        _invalidate(prog)
        result = prog.to_dict()
    _collect_garbage(ctx)
    if was_published:
        await ctx.show.send_manifest()
    _audit(
        ctx,
        user,
        "VIDEO_UPLOAD",
        programme_id,
        "ok",
        f"{filename} v{result['video']['version']} sha256={staged.sha256[:16]} {info.duration_s:.2f}s "
        f"{info.width}x{info.height}" + ("; programme unpublished" if was_published else ""),
        request,
    )
    return result


@router.put("/{programme_id}/motion")
async def upload_motion(
    programme_id: int,
    request: Request,
    filename: str = Query(min_length=1, max_length=255),
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    if _in_use(ctx, programme_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "programme is in use; stop playback before replacing content")
    if not filename.lower().endswith(".motion"):
        raise HTTPException(415, "motion files must have the .motion extension")
    with ctx.db.session() as s:
        _get(s, programme_id)
    try:
        staged = await ctx.store.receive(request.stream(), 512 * 1024 * 1024)
    except UploadError as exc:
        raise HTTPException(413, str(exc)) from exc
    try:
        mf = inspect_staged_motion(staged)
    except UploadError as exc:
        ctx.store.discard(staged)
        _audit(ctx, user, "MOTION_UPLOAD", programme_id, "rejected", str(exc), request)
        raise HTTPException(422, str(exc)) from exc
    ctx.store.commit(staged, ctx.store.motion_path(staged.sha256))
    with ctx.db.session() as s:
        prog = _get(s, programme_id)
        prog.motion_sha256 = staged.sha256
        prog.motion_filename = filename
        prog.motion_size = staged.size
        prog.motion_version += 1
        prog.motion_duration_s = mf.duration_s
        prog.motion_sample_rate_hz = mf.sample_rate_hz
        prog.motion_video_sha256 = mf.video_sha256
        prog.motion_programme_id = mf.programme_id
        was_published = prog.published
        prog.published = False
        _invalidate(prog)
        result = prog.to_dict()
    _collect_garbage(ctx)
    if was_published:
        await ctx.show.send_manifest()
    _audit(
        ctx,
        user,
        "MOTION_UPLOAD",
        programme_id,
        "ok",
        f"{filename} v{result['motion']['version']} sha256={staged.sha256[:16]} {mf.sample_count} samples "
        f"@{mf.sample_rate_hz:g}Hz" + ("; programme unpublished" if was_published else ""),
        request,
    )
    return result


def _run_validation(ctx: ServerContext, programme_id: int) -> tuple[bool, list[dict[str, Any]]]:
    with ctx.db.session() as s:
        prog = _get(s, programme_id)
        ok, checks = validate_programme(prog, ctx.store, ctx.cfg.content)
        prog.validation_status = "passed" if ok else "failed"
        prog.validation_report = report_json(checks)
        prog.validated_at = utcnow()
    return ok, checks


@router.post("/{programme_id}/validate")
def validate(
    programme_id: int,
    request: Request,
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    ok, checks = _run_validation(ctx, programme_id)
    failed = [c["check"] for c in checks if c["status"] == "fail"]
    _audit(
        ctx,
        user,
        "PROGRAMME_VALIDATE",
        programme_id,
        "ok" if ok else "error",
        ", ".join(failed) or "all checks passed",
        request,
    )
    return {"programme_id": programme_id, "passed": ok, "checks": checks}


@router.post("/{programme_id}/publish")
async def publish(
    programme_id: int,
    request: Request,
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    ok, checks = _run_validation(ctx, programme_id)
    if not ok:
        failed = [f"{c['check']}: {c['detail']}" for c in checks if c["status"] == "fail"]
        _audit(ctx, user, "PROGRAMME_PUBLISH", programme_id, "rejected", "; ".join(failed), request)
        raise HTTPException(
            status.HTTP_409_CONFLICT, {"message": "validation failed; programme not published", "checks": checks}
        )
    with ctx.db.session() as s:
        prog = _get(s, programme_id)
        prog.published = True
        prog.published_at = utcnow()
        result = prog.to_dict()
    await ctx.show.send_manifest()
    _audit(ctx, user, "PROGRAMME_PUBLISH", programme_id, "ok", f"revision {result['revision']}", request)
    return result


@router.post("/{programme_id}/unpublish")
async def unpublish(
    programme_id: int,
    request: Request,
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    if _in_use(ctx, programme_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "programme is in use; stop playback before unpublishing")
    with ctx.db.session() as s:
        prog = _get(s, programme_id)
        prog.published = False
        prog.updated_at = utcnow()
        result = prog.to_dict()
    await ctx.show.send_manifest()
    _audit(ctx, user, "PROGRAMME_UNPUBLISH", programme_id, "ok", "", request)
    return result


@router.get("/{programme_id}/validation")
def validation_report(
    programme_id: int, _: CurrentUser = Depends(require(Role.VIEWER)), ctx: ServerContext = Depends(get_ctx)
) -> dict[str, Any]:
    with ctx.db.session() as s:
        prog = _get(s, programme_id)
        return {
            "programme_id": programme_id,
            "status": prog.validation_status,
            "checks": json.loads(prog.validation_report or "[]"),
        }
