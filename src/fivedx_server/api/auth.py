"""Login/logout and user management."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select

from ..context import ServerContext
from ..db import SessionToken, User, utcnow
from ..protocol import new_id
from ..security import Role, hash_password, new_token, token_hash, verify_password
from .deps import CurrentUser, bearer_token, client_ip, current_user, get_ctx, require

router = APIRouter(prefix="/api/v1", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=256)


class UserCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,64}$")
    password: str = Field(min_length=8, max_length=256)
    role: str


class UserUpdate(BaseModel):
    role: str | None = None
    enabled: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=256)


def _user_dict(u: User) -> dict[str, object]:
    return {
        "id": u.id,
        "username": u.username,
        "role": u.role,
        "enabled": u.enabled,
        "created_at": u.created_at.isoformat() + "Z" if u.created_at else None,
        "last_login_at": u.last_login_at.isoformat() + "Z" if u.last_login_at else None,
    }


@router.post("/auth/login")
def login(body: LoginRequest, request: Request, ctx: ServerContext = Depends(get_ctx)) -> dict[str, object]:
    locked = ctx.throttle.locked(body.username)
    if locked:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"too many failed logins; retry in {int(locked)} s")
    with ctx.db.session() as s:
        user = s.scalar(select(User).where(func.lower(User.username) == body.username.lower()))
        ok = user is not None and user.enabled and verify_password(body.password, user.password_hash)
        if not ok or user is None:
            ctx.throttle.failure(body.username)
            ctx.audit.record(
                request_id=new_id(),
                user=body.username[:64],
                action="LOGIN",
                result="rejected",
                detail="invalid credentials",
                source=client_ip(request),
            )
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid username or password")
        ctx.throttle.success(body.username)
        token = new_token()
        expires = utcnow() + dt.timedelta(hours=ctx.cfg.security.session_ttl_hours)
        s.add(SessionToken(token_hash=token_hash(token), user_id=user.id, expires_at=expires))
        s.execute(delete(SessionToken).where(SessionToken.expires_at < utcnow()))
        user.last_login_at = utcnow()
        username, role = user.username, user.role
    ctx.audit.record(request_id=new_id(), user=username, action="LOGIN", result="ok", source=client_ip(request))
    return {"token": token, "username": username, "role": role, "expires_at": expires.isoformat() + "Z"}


@router.post("/auth/logout")
def logout(
    request: Request, user: CurrentUser = Depends(current_user), ctx: ServerContext = Depends(get_ctx)
) -> dict[str, str]:
    token = bearer_token(request)
    if token:
        with ctx.db.session() as s:
            s.execute(delete(SessionToken).where(SessionToken.token_hash == token_hash(token)))
    ctx.audit.record(request_id=new_id(), user=user.username, action="LOGOUT", result="ok", source=client_ip(request))
    return {"result": "ok"}


@router.get("/auth/me")
def me(user: CurrentUser = Depends(current_user)) -> dict[str, object]:
    return {"id": user.id, "username": user.username, "role": user.role.name}


@router.post("/auth/password")
def change_password(
    body: PasswordChange,
    request: Request,
    user: CurrentUser = Depends(current_user),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, str]:
    with ctx.db.session() as s:
        row = s.get(User, user.id)
        if row is None or not verify_password(body.current_password, row.password_hash):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "current password is wrong")
        row.password_hash = hash_password(body.new_password)
        s.execute(delete(SessionToken).where(SessionToken.user_id == user.id))
    ctx.audit.record(
        request_id=new_id(), user=user.username, action="PASSWORD_CHANGE", result="ok", source=client_ip(request)
    )
    return {"result": "ok"}


@router.get("/users")
def list_users(
    _: CurrentUser = Depends(require(Role.ADMIN)), ctx: ServerContext = Depends(get_ctx)
) -> list[dict[str, object]]:
    with ctx.db.session() as s:
        return [_user_dict(u) for u in s.scalars(select(User).order_by(User.username))]


@router.post("/users", status_code=201)
def create_user(
    body: UserCreate,
    request: Request,
    admin: CurrentUser = Depends(require(Role.ADMIN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, object]:
    try:
        role = Role.parse(body.role)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    with ctx.db.session() as s:
        if s.scalar(select(User).where(func.lower(User.username) == body.username.lower())):
            raise HTTPException(status.HTTP_409_CONFLICT, "username already exists")
        u = User(username=body.username, password_hash=hash_password(body.password), role=role.name, enabled=True)
        s.add(u)
        s.flush()
        result = _user_dict(u)
    ctx.audit.record(
        request_id=new_id(),
        user=admin.username,
        action="USER_CREATE",
        result="ok",
        detail=f"{body.username} ({role.name})",
        source=client_ip(request),
    )
    return result


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    body: UserUpdate,
    request: Request,
    admin: CurrentUser = Depends(require(Role.ADMIN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, object]:
    with ctx.db.session() as s:
        u = s.get(User, user_id)
        if u is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "user not found")
        changes = []
        if body.role is not None:
            try:
                new_role = Role.parse(body.role).name
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            if u.id == admin.id and new_role != Role.ADMIN.name:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "you cannot remove your own ADMIN role")
            u.role = new_role
            changes.append(f"role={new_role}")
        if body.enabled is not None:
            if u.id == admin.id and not body.enabled:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "you cannot disable yourself")
            u.enabled = body.enabled
            changes.append(f"enabled={body.enabled}")
        if body.password is not None:
            u.password_hash = hash_password(body.password)
            changes.append("password reset")
        if body.enabled is False or body.password is not None or body.role is not None:
            s.execute(delete(SessionToken).where(SessionToken.user_id == u.id))
        result = _user_dict(u)
    ctx.audit.record(
        request_id=new_id(),
        user=admin.username,
        action="USER_UPDATE",
        result="ok",
        detail=f"{result['username']}: {', '.join(changes)}",
        source=client_ip(request),
    )
    return result


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    request: Request,
    admin: CurrentUser = Depends(require(Role.ADMIN)),
    ctx: ServerContext = Depends(get_ctx),
) -> dict[str, str]:
    if user_id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "you cannot delete yourself")
    with ctx.db.session() as s:
        u = s.get(User, user_id)
        if u is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "user not found")
        name = u.username
        s.delete(u)
    ctx.audit.record(
        request_id=new_id(),
        user=admin.username,
        action="USER_DELETE",
        result="ok",
        detail=name,
        source=client_ip(request),
    )
    return {"result": "ok"}
