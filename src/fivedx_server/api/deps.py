"""Authentication dependencies for the REST API."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status

from ..context import ServerContext
from ..db import SessionToken, User, utcnow
from ..security import Role, token_hash


def get_ctx(request: Request) -> ServerContext:
    ctx: ServerContext = request.app.state.ctx
    return ctx


@dataclass
class CurrentUser:
    id: int
    username: str
    role: Role


def bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return None


def user_for_token(ctx: ServerContext, token: str | None) -> CurrentUser | None:
    if not token:
        return None
    with ctx.db.session() as s:
        row = s.query(SessionToken).filter(SessionToken.token_hash == token_hash(token)).one_or_none()
        if row is None or row.expires_at < utcnow():
            return None
        user = s.get(User, row.user_id)
        if user is None or not user.enabled:
            return None
        return CurrentUser(user.id, user.username, Role.parse(user.role))


def current_user(request: Request, ctx: ServerContext = Depends(get_ctx)) -> CurrentUser:
    user = user_for_token(ctx, bearer_token(request))
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "authentication required", headers={"WWW-Authenticate": "Bearer"}
        )
    return user


def require(role: Role) -> Callable[[CurrentUser], CurrentUser]:
    def checker(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        if user.role < role:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"requires role {role.name} or higher")
        return user

    return checker


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""
