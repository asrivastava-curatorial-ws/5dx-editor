"""Players that ask to be let in (see joining.py)."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from ..context import ServerContext
from ..joining import JoinError, free_name
from ..protocol import DEVICE_ID_PATTERN, new_id
from ..security import Role
from .deps import CurrentUser, client_ip, get_ctx, require

router = APIRouter(prefix="/api/v1/join", tags=["joining"])


class Ask(BaseModel):
    code: str = Field(min_length=4, max_length=4)
    device: str = Field(default="", max_length=80)
    app_version: str = Field(default="", max_length=32)


class Answer(BaseModel):
    accept: bool
    client_id: str = Field(default="", max_length=64)      # empty: the first free name


@router.post("", status_code=status.HTTP_201_CREATED)
def ask(body: Ask, request: Request, ctx: ServerContext = Depends(get_ctx)) -> dict[str, Any]:
    """A player asks to be let in; it needs no account, and gets nothing yet but the number of its request."""
    if not ctx.cfg.devices.joining:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "this theatre takes only players with a setup file")
    try:
        entry = ctx.joining.ask(body.code, _plain(body.device), _plain(body.app_version), client_ip(request))
    except JoinError as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS if "many" in str(exc) else 422, str(exc)) from exc
    return {"id": entry.id}


@router.get("/{request_id}")
def state(request_id: str, ctx: ServerContext = Depends(get_ctx)) -> dict[str, Any]:
    """What became of a request. An accepted player gets its name and its key here, once."""
    entry = ctx.joining.get(request_id)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such request")
    if entry.state == "waiting":
        return {"state": "waiting"}
    ctx.joining.drop(request_id)
    if entry.state == "refused":
        return {"state": "refused"}
    return {"state": "accepted", "client_id": entry.client_id, "device_key": ctx.secrets.device_key(entry.client_id)}


@router.delete("/{request_id}")
def withdraw(request_id: str, ctx: ServerContext = Depends(get_ctx)) -> dict[str, str]:
    """The player does not want to join any more."""
    ctx.joining.drop(request_id)
    return {"result": "ok"}


@router.get("")
def waiting(
    _: CurrentUser = Depends(require(Role.TECHNICIAN)), ctx: ServerContext = Depends(get_ctx)
) -> dict[str, Any]:
    entries = ctx.joining.waiting()
    return {
        "waiting": [
            {"id": e.id, "code": e.code, "device": e.device, "app_version": e.app_version, "address": e.address,
             "age_s": round(ctx.joining.age(e), 1)}
            for e in entries
        ],
        "suggested": _free_name(ctx) if entries else "",
    }


@router.post("/{request_id}")
def answer(
    request_id: str,
    body: Answer,
    request: Request,
    user: CurrentUser = Depends(require(Role.TECHNICIAN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, Any]:
    """Somebody has compared the codes: the player is let in under a name, or not."""
    name = (body.client_id or _free_name(ctx)) if body.accept else ""
    if body.accept and not re.match(DEVICE_ID_PATTERN, name):
        raise HTTPException(422, "a player's name: letters, digits, - _ .")
    try:
        entry = ctx.joining.answer(request_id, name)
    except JoinError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    ctx.audit.record(
        request_id=new_id(),
        user=user.username,
        action="PLAYER_JOIN",
        result="ok" if body.accept else "refused",
        detail=f"{name or entry.device}: {entry.device} at {entry.address}",
        source=client_ip(request),
    )
    return {"state": entry.state, "client_id": entry.client_id}


def _free_name(ctx: ServerContext) -> str:
    taken = {str(d["device_id"]) for d in ctx.devices.list_registry()} | set(ctx.devices.sessions)
    return free_name(taken, ctx.cfg.devices.vr_prefix)


def _plain(text: str) -> str:
    return "".join(c for c in text if c.isprintable()).strip()
