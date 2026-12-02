"""WebSocket endpoints: devices (/ws/v1/device) and operator dashboard (/ws/v1/operator)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import secrets

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from . import __version__
from .context import ServerContext
from .devices import DeviceSession
from .protocol import (
    PROTOCOL_VERSION,
    AuthChallenge,
    AuthResponse,
    AuthResult,
    Envelope,
    ErrorCode,
    ErrorPayload,
    HeartbeatClient,
    HeartbeatServer,
    MsgType,
    ProtocolError,
    ReadyPayload,
    RegisterPayload,
    StatusPayload,
    TimeSyncReply,
    TimeSyncRequest,
    check_version_compatible,
    decode,
    encode,
    make_message,
    new_id,
    parse_payload,
)
from .security import verify_device_mac

log = logging.getLogger(__name__)
router = APIRouter()
HANDSHAKE_TIMEOUT_S = 10.0


async def _recv(ws: WebSocket, timeout: float | None = None) -> Envelope:
    text = await asyncio.wait_for(ws.receive_text(), timeout=timeout)
    return decode(text)


async def _send_error(ws: WebSocket, ctx: ServerContext, code: str, message: str, fatal: bool) -> None:
    with contextlib.suppress(Exception):
        await ws.send_text(
            encode(
                make_message(MsgType.ERROR, ErrorPayload(code=code, message=message, fatal=fatal), ts=ctx.clock.now())
            )
        )


@router.websocket("/ws/v1/device")
async def device_endpoint(ws: WebSocket) -> None:
    ctx: ServerContext = ws.app.state.ctx
    await ws.accept()
    address = ws.client.host if ws.client else ""
    session: DeviceSession | None = None
    device_id = "?"
    try:
        env = await _recv(ws, HANDSHAKE_TIMEOUT_S)
        if env.type != MsgType.REGISTER:
            raise ProtocolError(ErrorCode.NOT_AUTHENTICATED, "first message must be REGISTER")
        reg: RegisterPayload = parse_payload(env, "c2s")
        device_id = reg.device_id
        if not check_version_compatible(reg.protocol_version):
            raise ProtocolError(
                ErrorCode.UNSUPPORTED_PROTOCOL,
                f"device protocol {reg.protocol_version} incompatible with server {PROTOCOL_VERSION}",
            )
        nonce = secrets.token_hex(16)
        await ws.send_text(
            encode(
                make_message(
                    MsgType.AUTHENTICATE,
                    AuthChallenge(nonce=nonce, server_version=__version__),
                    ts=ctx.clock.now(),
                )
            )
        )
        env = await _recv(ws, HANDSHAKE_TIMEOUT_S)
        if env.type != MsgType.AUTHENTICATE:
            raise ProtocolError(ErrorCode.NOT_AUTHENTICATED, "expected AUTHENTICATE")
        auth: AuthResponse = parse_payload(env, "c2s")
        key = ctx.secrets.device_key(reg.device_id)
        if (
            auth.device_id != reg.device_id
            or auth.nonce != nonce
            or not verify_device_mac(key, reg.device_id, nonce, auth.mac)
        ):
            ctx.audit.record(
                request_id=new_id(),
                user=reg.device_id,
                action="DEVICE_AUTH",
                result="rejected",
                detail="bad HMAC",
                source=address,
            )
            await _send_error(ws, ctx, ErrorCode.AUTH_FAILED, "authentication failed", True)
            await ws.close(code=4401)
            return
        if not ctx.devices.is_enabled(reg.device_id):
            await _send_error(ws, ctx, ErrorCode.DEVICE_DISABLED, "device disabled by administrator", True)
            await ws.close(code=4403)
            return
        if not ctx.cfg.devices.auto_register and not ctx.devices.is_known(reg.device_id):
            await _send_error(ws, ctx, ErrorCode.AUTH_FAILED, "device not registered", True)
            await ws.close(code=4403)
            return
        ctx.devices.record_registration(reg, address)
        session = DeviceSession(
            device_id=reg.device_id,
            device_type=reg.device_type,
            ws=ws,
            address=address,
            app_version=reg.app_version,
            capabilities=reg.capabilities,
        )
        previous = ctx.devices.add(session)
        if previous is not None:
            previous.closed = True
            with contextlib.suppress(Exception):
                await previous.ws.close(code=4409)
        await session.send(
            make_message(
                MsgType.AUTHENTICATE,
                AuthResult(
                    session_id=session.session_id,
                    content_token=session.content_token,
                    heartbeat_interval_s=ctx.cfg.devices.heartbeat_interval_s,
                    offline_timeout_s=ctx.cfg.devices.offline_timeout_s,
                    server_version=__version__,
                    server_time=ctx.clock.now(),
                ),
                ts=ctx.clock.now(),
            )
        )
        log.info(
            "device connected",
            extra={"device_id": reg.device_id, "device_type": str(reg.device_type), "address": address},
        )
        ctx.audit.record(
            request_id=new_id(),
            user=reg.device_id,
            action="DEVICE_CONNECT",
            result="ok",
            detail=f"{reg.device_type} v{reg.app_version}",
            source=address,
        )
        await ctx.show.on_device_authenticated(session)
        await _device_loop(ctx, ws, session)
    except WebSocketDisconnect:
        pass
    except TimeoutError:
        await _send_error(ws, ctx, ErrorCode.NOT_AUTHENTICATED, "handshake timeout", True)
        with contextlib.suppress(Exception):
            await ws.close(code=4408)
    except ProtocolError as exc:
        log.warning("protocol error", extra={"device_id": device_id, "code": exc.code, "error": exc.message})
        await _send_error(ws, ctx, exc.code, exc.message, True)
        with contextlib.suppress(Exception):
            await ws.close(code=4400)
    finally:
        if session is not None:
            was_current = ctx.devices.sessions.get(session.device_id) is session
            ctx.devices.remove(session)
            if was_current:
                log.info("device disconnected", extra={"device_id": session.device_id})
                ctx.audit.record(
                    request_id=new_id(), user=session.device_id, action="DEVICE_DISCONNECT", result="ok", source=address
                )


async def _device_loop(ctx: ServerContext, ws: WebSocket, session: DeviceSession) -> None:
    while not session.closed:
        text = await ws.receive_text()
        t1 = ctx.clock.now()
        ctx.devices.touch(session)
        try:
            env = decode(text)
            if env.type == MsgType.TIME_SYNC:
                req: TimeSyncRequest = parse_payload(env, "c2s")
                await session.send(
                    make_message(
                        MsgType.TIME_SYNC,
                        TimeSyncReply(t0=req.t0, t1=t1, t2=ctx.clock.now()),
                        ts=ctx.clock.now(),
                        request_id=env.id,
                    )
                )
            elif env.type == MsgType.HEARTBEAT:
                hb: HeartbeatClient = parse_payload(env, "c2s")
                session.heartbeat_state = hb.state
                await session.send(make_message(MsgType.HEARTBEAT, HeartbeatServer(server_time=t1), ts=t1))
            elif env.type == MsgType.STATUS:
                status: StatusPayload = parse_payload(env, "c2s")
                session.status = status.model_dump(mode="json")
                session.status_at = session.last_seen
            elif env.type == MsgType.READY:
                ready: ReadyPayload = parse_payload(env, "c2s")
                await ctx.show.on_ready(session, ready)
            elif env.type == MsgType.SYNC:
                parse_payload(env, "c2s")
                await ctx.show.send_sync(session, force=False)
            elif env.type == MsgType.ERROR:
                err: ErrorPayload = parse_payload(env, "c2s")
                session.add_error(f"{err.code}: {err.message}")
                log.warning(
                    "device error", extra={"device_id": session.device_id, "code": err.code, "error": err.message}
                )
            else:
                raise ProtocolError(ErrorCode.BAD_MESSAGE, f"{env.type} is not accepted from devices")
        except ProtocolError as exc:
            session.add_error(f"protocol: {exc.message}")
            await session.send(
                make_message(MsgType.ERROR, ErrorPayload(code=exc.code, message=exc.message), ts=ctx.clock.now())
            )


@router.websocket("/ws/v1/operator")
async def operator_endpoint(ws: WebSocket) -> None:
    from .api.deps import user_for_token

    ctx: ServerContext = ws.app.state.ctx
    token = ws.query_params.get("token")
    user = user_for_token(ctx, token)
    if user is None:
        await ws.close(code=4401)
        return
    await ws.accept()

    async def reader() -> None:
        with contextlib.suppress(Exception):
            while True:
                await ws.receive_text()

    reader_task = asyncio.create_task(reader())
    try:
        while not reader_task.done():
            if user_for_token(ctx, token) is None:
                await ws.close(code=4401)
                break
            await ws.send_json({"type": "state", "show": ctx.show.snapshot(), "devices": ctx.devices.snapshot()})
            await asyncio.sleep(0.5)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        reader_task.cancel()
