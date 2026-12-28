"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from importlib import resources

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .api import auth, devices, joining, playback, programmes, system
from .config import Config
from .context import ServerContext, build_context
from .db import User
from .joining import start_beacon
from .security import Role, hash_password
from .ws import router as ws_router

log = logging.getLogger(__name__)


def ensure_initial_admin(ctx: ServerContext) -> str | None:
    """Create user 'admin' when the database has no users. Returns the password file path if generated."""
    import os
    import secrets

    with ctx.db.session() as s:
        if s.query(User).count() > 0:
            return None
        password = ctx.cfg.security.initial_admin_password or secrets.token_urlsafe(12)
        s.add(User(username="admin", password_hash=hash_password(password), role=Role.ADMIN.name, enabled=True))
    if ctx.cfg.security.initial_admin_password:
        return None
    path = ctx.cfg.data_path / "initial-admin-password.txt"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(password + "\n")
    log.warning("created initial ADMIN user 'admin'; password written to %s (delete it after first login)", path)
    return str(path)


def create_app(cfg: Config, ctx: ServerContext | None = None) -> FastAPI:
    context = ctx or build_context(cfg)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        ensure_initial_admin(context)
        supervisor = asyncio.create_task(context.devices.supervise())
        beacon = await start_beacon(cfg.devices.finder_port if cfg.devices.joining else 0, cfg.server.port, __version__)
        log.info(
            "control server started",
            extra={"version": __version__, "port": cfg.server.port, "data_dir": str(cfg.data_path)},
        )
        try:
            yield
        finally:
            supervisor.cancel()
            if beacon is not None:
                beacon.close()
            await context.show.shutdown()
            for sess in list(context.devices.sessions.values()):
                with contextlib.suppress(Exception):
                    await sess.ws.close(code=1001)
            context.db.dispose()

    app = FastAPI(
        title="5Dx Control Server",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.ctx = context
    for r in (auth.router, programmes.router, playback.router, devices.router, joining.router, system.router, ws_router):
        app.include_router(r)

    web_dir = resources.files("fivedx_server") / "web"
    app.mount("/static", StaticFiles(directory=str(web_dir)), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(str(web_dir / "index.html"), headers={"Cache-Control": "no-cache"})

    @app.exception_handler(ValueError)
    async def value_error(_request: object, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    return app
