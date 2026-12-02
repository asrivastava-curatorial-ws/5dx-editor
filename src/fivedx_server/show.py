"""Show coordinator: the single authoritative programme timeline.

All VR players and motion controllers receive the same timeline (programme id,
timeline id, epoch in master-clock seconds). Playback is always *scheduled*:
commands carry a future master-clock time (start_at / pause_at / resume_at) so
that every device acts at the same instant regardless of network latency.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select

from .audit import AuditLogger
from .clock import MasterClock
from .config import Config
from .content import programme_asset
from .db import Database, Programme
from .devices import DeviceManager, DeviceSession
from .protocol import (
    BlackScreenPayload,
    DeviceType,
    ManifestPayload,
    MsgType,
    PausePayload,
    PlayPayload,
    PreparePayload,
    ProgrammeAsset,
    ReadyPayload,
    RestartPayload,
    ResumePayload,
    StopPayload,
    SyncState,
    Timeline,
    TimelineState,
    loop_count,
    make_message,
    new_id,
)

log = logging.getLogger(__name__)

ACTIONS = ("PLAY", "PAUSE", "RESUME", "STOP", "RESTART", "SYNC", "BLACK_SCREEN")


@dataclass
class CommandResult:
    request_id: str
    action: str
    result: str  # accepted | ok | rejected | error
    detail: str
    programme_id: int | None
    timestamp: str
    user: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CommandRejected(Exception):
    pass


class ShowController:
    def __init__(
        self,
        cfg: Config,
        db: Database,
        clock: MasterClock,
        devices: DeviceManager,
        audit: AuditLogger,
        state_path: Path,
    ) -> None:
        self.cfg = cfg
        self.db = db
        self.clock = clock
        self.devices = devices
        self.audit = audit
        self.state_path = state_path
        self.timeline = Timeline()
        self.black_screen = False
        self.phase_detail = ""
        self.last_command: CommandResult | None = None
        self._transition: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()
        self._load_state()

    # ------------------------------------------------------------ state
    def _load_state(self) -> None:
        if not self.state_path.exists():
            return
        try:
            data = json.loads(self.state_path.read_text())
            tl = Timeline.model_validate(data.get("timeline", {}))
            if tl.state == TimelineState.PREPARING:
                tl.state = TimelineState.STOPPED
            self.timeline = tl
            self.black_screen = bool(data.get("black_screen", False))
            log.info("restored show state", extra={"state": str(tl.state), "programme_id": tl.programme_id})
        except (ValueError, OSError) as exc:
            log.error("ignoring unreadable show state", extra={"error": str(exc)})

    def _persist(self) -> None:
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"timeline": self.timeline.model_dump(mode="json"), "black_screen": self.black_screen})
        )
        os.replace(tmp, self.state_path)

    def _set_timeline(self, **values: Any) -> Timeline:
        values.setdefault("loop", self.timeline.loop)
        self.timeline = Timeline(server_time=self.clock.now(), **values)
        self._persist()
        return self.timeline

    def _next_timeline_id(self) -> int:
        return self.timeline.timeline_id + 1

    def timeline_now(self) -> Timeline:
        tl = self.timeline.model_copy()
        tl.server_time = self.clock.now()
        return tl

    def snapshot(self) -> dict[str, Any]:
        now = self.clock.now()
        tl = self.timeline
        name = None
        if tl.programme_id is not None:
            with self.db.session() as s:
                prog = s.get(Programme, tl.programme_id)
                name = prog.name if prog else None
        position = tl.position_at(now)
        return {
            "server_time": now,
            "timeline": tl.model_dump(mode="json"),
            "programme_name": name,
            "position_s": position,
            "loop_count": loop_count(tl.epoch, tl.duration_s, now) if tl.state == TimelineState.PLAYING else 0,
            "black_screen": self.black_screen,
            "transition_active": self._transition is not None and not self._transition.done(),
            "phase_detail": self.phase_detail,
            "last_command": self.last_command.to_dict() if self.last_command else None,
        }

    # -------------------------------------------------------- programmes
    def _published_assets(self) -> list[ProgrammeAsset]:
        with self.db.session() as s:
            progs = s.scalars(select(Programme).where(Programme.published.is_(True)).order_by(Programme.id)).all()
            return [programme_asset(p) for p in progs if p.video_sha256]

    def _programme_asset(self, programme_id: int, require_published: bool = True) -> ProgrammeAsset:
        with self.db.session() as s:
            prog = s.get(Programme, programme_id)
            if prog is None:
                raise CommandRejected(f"programme {programme_id} does not exist")
            if require_published and not prog.published:
                raise CommandRejected(f"programme {programme_id} is not published")
            return programme_asset(prog)

    async def send_manifest(self, session: DeviceSession | None = None) -> None:
        msg = make_message(MsgType.MANIFEST, ManifestPayload(programmes=self._published_assets()), ts=self.clock.now())
        if session is None:
            await self.devices.broadcast(msg)
        else:
            await session.send(msg)

    # ----------------------------------------------------- device events
    async def on_device_authenticated(self, session: DeviceSession) -> None:
        await self.send_manifest(session)
        tl = self.timeline
        if tl.programme_id is not None and tl.state in (
            TimelineState.PLAYING,
            TimelineState.PAUSED,
            TimelineState.PREPARING,
        ):
            try:
                asset = self._programme_asset(tl.programme_id, require_published=False)
            except CommandRejected:
                return
            await session.send(
                make_message(
                    MsgType.PREPARE,
                    PreparePayload(
                        programme=asset, timeline_id=tl.timeline_id, deadline_s=self.cfg.playback.prepare_timeout_s
                    ),
                    ts=self.clock.now(),
                )
            )
        else:
            await self.send_sync(session)

    async def on_ready(self, session: DeviceSession, ready: ReadyPayload) -> None:
        session.ready[ready.programme_id] = ready
        if not ready.ok:
            session.add_error(f"not ready for programme {ready.programme_id}: {ready.detail}")
        tl = self.timeline
        if (
            ready.ok
            and ready.programme_id == tl.programme_id
            and tl.state in (TimelineState.PLAYING, TimelineState.PAUSED)
        ):
            # late joiner (connected or finished preparing after the start): give it the live timeline
            await self.send_sync(session)

    async def send_sync(self, session: DeviceSession, force: bool = False) -> None:
        await session.send(
            make_message(
                MsgType.SYNC,
                SyncState(timeline=self.timeline_now(), force=force, black_screen=self.black_screen),
                ts=self.clock.now(),
            )
        )

    # ---------------------------------------------------------- commands
    async def execute(
        self,
        action: str,
        user: str,
        programme_id: int | None = None,
        enabled: bool | None = None,
        source: str = "",
    ) -> CommandResult:
        action = action.upper()
        request_id = new_id()
        if action not in ACTIONS:
            raise ValueError(f"unknown action {action}")
        async with self._lock:
            try:
                result, detail, prog_id = await self._dispatch(action, request_id, user, programme_id, enabled)
            except CommandRejected as exc:
                result, detail, prog_id = "rejected", str(exc), programme_id
            except Exception as exc:
                log.exception("command failed")
                result, detail, prog_id = "error", f"internal error: {exc}", programme_id
        cmd = CommandResult(
            request_id=request_id,
            action=action,
            result=result,
            detail=detail,
            programme_id=prog_id,
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            user=user,
        )
        self.last_command = cmd
        self.audit.record(
            request_id=request_id,
            user=user,
            action=action,
            result=result,
            programme_id=prog_id,
            detail=detail,
            source=source,
        )
        return cmd

    async def _dispatch(
        self, action: str, request_id: str, user: str, programme_id: int | None, enabled: bool | None
    ) -> tuple[str, str, int | None]:
        tl = self.timeline
        busy = self._transition is not None and not self._transition.done()
        now = self.clock.now()
        pb = self.cfg.playback

        if action == "PLAY":
            if programme_id is None:
                raise CommandRejected("PLAY requires a programme id")
            asset = self._programme_asset(programme_id)
            await self._cancel_transition()
            timeline_id = self._next_timeline_id()
            self._transition = asyncio.create_task(self._run_play(asset, timeline_id, request_id, user))
            return "accepted", f"preparing programme {programme_id} ({asset.name})", programme_id

        if action == "STOP":
            await self._cancel_transition()
            stop_at = now + 0.1
            prog = tl.programme_id
            self._set_timeline(
                timeline_id=self._next_timeline_id(),
                state=TimelineState.STOPPED,
                programme_id=prog,
                position_s=0.0,
                duration_s=tl.duration_s,
            )
            sent = await self.devices.broadcast(
                make_message(
                    MsgType.STOP,
                    StopPayload(programme_id=prog, timeline_id=self.timeline.timeline_id, stop_at=stop_at),
                    ts=now,
                    request_id=request_id,
                )
            )
            self.phase_detail = ""
            return "ok", f"stop sent to {sent} device(s)", prog

        if action == "PAUSE":
            if busy:
                raise CommandRejected("a programme transition is in progress")
            if tl.state != TimelineState.PLAYING or tl.programme_id is None:
                raise CommandRejected(f"cannot pause while {tl.state}")
            pause_at = now + pb.command_lead_s
            position = tl.position_at(pause_at)
            if position < 0:
                raise CommandRejected("programme has not started yet")
            self._set_timeline(
                timeline_id=self._next_timeline_id(),
                state=TimelineState.PAUSED,
                programme_id=tl.programme_id,
                position_s=position,
                duration_s=tl.duration_s,
            )
            sent = await self.devices.broadcast(
                make_message(
                    MsgType.PAUSE,
                    PausePayload(
                        programme_id=tl.programme_id,
                        timeline_id=self.timeline.timeline_id,
                        pause_at=pause_at,
                        position_s=position,
                    ),
                    ts=now,
                    request_id=request_id,
                )
            )
            return "ok", f"pause at position {position:.3f}s sent to {sent} device(s)", tl.programme_id

        if action == "RESUME":
            if busy:
                raise CommandRejected("a programme transition is in progress")
            if tl.state != TimelineState.PAUSED or tl.programme_id is None:
                raise CommandRejected(f"cannot resume while {tl.state}")
            resume_at = now + pb.resume_lead_s
            position = tl.position_s
            self._set_timeline(
                timeline_id=self._next_timeline_id(),
                state=TimelineState.PLAYING,
                programme_id=tl.programme_id,
                epoch=resume_at - position,
                start_at=resume_at,
                position_s=position,
                duration_s=tl.duration_s,
            )
            sent = await self.devices.broadcast(
                make_message(
                    MsgType.RESUME,
                    ResumePayload(
                        programme_id=tl.programme_id,
                        timeline_id=self.timeline.timeline_id,
                        resume_at=resume_at,
                        position_s=position,
                    ),
                    ts=now,
                    request_id=request_id,
                )
            )
            return "ok", f"resume from {position:.3f}s sent to {sent} device(s)", tl.programme_id

        if action == "RESTART":
            if busy:
                raise CommandRejected("a programme transition is in progress")
            if tl.programme_id is None or tl.state == TimelineState.IDLE:
                raise CommandRejected("no programme loaded; use PLAY")
            asset = self._programme_asset(tl.programme_id, require_published=False)
            start_at = now + pb.start_lead_s
            self._set_timeline(
                timeline_id=self._next_timeline_id(),
                state=TimelineState.PLAYING,
                programme_id=asset.programme_id,
                epoch=start_at,
                start_at=start_at,
                duration_s=asset.duration_s,
                loop=asset.loop,
            )
            sent = await self.devices.broadcast(
                make_message(
                    MsgType.RESTART,
                    RestartPayload(
                        programme_id=asset.programme_id,
                        timeline_id=self.timeline.timeline_id,
                        start_at=start_at,
                        duration_s=asset.duration_s,
                        loop=asset.loop,
                    ),
                    ts=now,
                    request_id=request_id,
                )
            )
            return "ok", f"restart scheduled at +{pb.start_lead_s:.1f}s for {sent} device(s)", asset.programme_id

        if action == "SYNC":
            sync = make_message(
                MsgType.SYNC,
                SyncState(timeline=self.timeline_now(), force=True, black_screen=self.black_screen),
                ts=now,
                request_id=request_id,
            )
            sent = await self.devices.broadcast(sync)
            return "ok", f"forced resynchronisation sent to {sent} device(s)", tl.programme_id

        if action == "BLACK_SCREEN":
            self.black_screen = (not self.black_screen) if enabled is None else bool(enabled)
            self._persist()
            sent = await self.devices.broadcast(
                make_message(
                    MsgType.BLACK_SCREEN,
                    BlackScreenPayload(enabled=self.black_screen),
                    ts=now,
                    request_id=request_id,
                ),
                device_type=DeviceType.VR_PLAYER,
            )
            state = "ON" if self.black_screen else "OFF"
            return "ok", f"black screen {state} sent to {sent} VR player(s)", tl.programme_id

        raise CommandRejected(f"unsupported action {action}")

    async def _cancel_transition(self) -> None:
        task = self._transition
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        self._transition = None

    async def _run_play(self, asset: ProgrammeAsset, timeline_id: int, request_id: str, user: str) -> None:
        pb = self.cfg.playback
        pid = asset.programme_id
        try:
            tl = self.timeline
            if tl.state in (TimelineState.PLAYING, TimelineState.PAUSED) and tl.programme_id not in (None, pid):
                # programme switch: stop the current programme everywhere first
                now = self.clock.now()
                self.phase_detail = f"stopping programme {tl.programme_id}"
                await self.devices.broadcast(
                    make_message(
                        MsgType.STOP,
                        StopPayload(programme_id=tl.programme_id, timeline_id=timeline_id, stop_at=now + 0.1),
                        ts=now,
                        request_id=request_id,
                    )
                )
                self._set_timeline(
                    timeline_id=timeline_id,
                    state=TimelineState.STOPPED,
                    programme_id=tl.programme_id,
                    duration_s=tl.duration_s,
                )
                await asyncio.sleep(pb.transition_gap_s)

            self._set_timeline(
                timeline_id=timeline_id,
                state=TimelineState.PREPARING,
                programme_id=pid,
                duration_s=asset.duration_s,
                loop=asset.loop,
            )
            targets = self.devices.active()
            for s in targets:
                s.ready.pop(pid, None)
            await self.devices.broadcast(
                make_message(
                    MsgType.PREPARE,
                    PreparePayload(programme=asset, timeline_id=timeline_id, deadline_s=pb.prepare_timeout_s),
                    ts=self.clock.now(),
                    request_id=request_id,
                )
            )
            deadline = time.monotonic() + pb.prepare_timeout_s
            while True:
                active = self.devices.active()
                ready = [s for s in active if s.is_ready(pid, timeline_id) is True]
                failed = [s for s in active if s.is_ready(pid, timeline_id) is False]
                pending = [s for s in active if s.is_ready(pid, timeline_id) is None]
                self.phase_detail = f"preparing programme {pid}: {len(ready)}/{len(active)} ready" + (
                    f", {len(failed)} failed" if failed else ""
                )
                if not pending or time.monotonic() > deadline:
                    break
                await asyncio.sleep(0.1)

            if active and not ready:
                raise CommandRejected("no device became ready: " + _names(failed or pending))
            if pb.start_policy == "all_ready" and (failed or pending):
                raise CommandRejected("start policy all_ready: not ready: " + _names(failed + pending))

            start_at = self.clock.now() + pb.start_lead_s
            self._set_timeline(
                timeline_id=timeline_id,
                state=TimelineState.PLAYING,
                programme_id=pid,
                epoch=start_at,
                start_at=start_at,
                duration_s=asset.duration_s,
                loop=asset.loop,
            )
            await self.devices.broadcast(
                make_message(
                    MsgType.PLAY,
                    PlayPayload(
                        programme_id=pid,
                        timeline_id=timeline_id,
                        start_at=start_at,
                        position_s=0.0,
                        duration_s=asset.duration_s,
                        loop=asset.loop,
                    ),
                    ts=self.clock.now(),
                    request_id=request_id,
                )
            )
            detail = f"started at master {start_at:.3f}; ready {len(ready)}/{len(active)}"
            if failed or pending:
                detail += "; late/failed: " + _names(failed + pending)
            self.phase_detail = ""
            self._complete(request_id, user, "ok", detail, pid)
        except asyncio.CancelledError:
            self._complete(request_id, user, "cancelled", "superseded by a newer command", pid)
            raise
        except CommandRejected as exc:
            self._set_timeline(
                timeline_id=timeline_id, state=TimelineState.STOPPED, programme_id=pid, duration_s=asset.duration_s
            )
            await self.devices.broadcast(
                make_message(
                    MsgType.STOP,
                    StopPayload(programme_id=pid, timeline_id=timeline_id, stop_at=self.clock.now()),
                    ts=self.clock.now(),
                    request_id=request_id,
                )
            )
            self.phase_detail = f"PLAY {pid} failed: {exc}"
            self._complete(request_id, user, "error", str(exc), pid)
        except Exception as exc:
            log.exception("play transition failed")
            self.phase_detail = f"PLAY {pid} failed: {exc}"
            self._complete(request_id, user, "error", f"internal error: {exc}", pid)

    def _complete(self, request_id: str, user: str, result: str, detail: str, pid: int | None) -> None:
        self.audit.record(
            request_id=request_id, user=user, action="PLAY", result=result, programme_id=pid, detail=detail
        )
        self.last_command = CommandResult(
            request_id=request_id,
            action="PLAY",
            result=result,
            detail=detail,
            programme_id=pid,
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            user=user,
        )

    async def wait_idle(self) -> None:
        """Wait for a pending transition (used by tests and the CLI)."""
        if self._transition is not None:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._transition

    async def shutdown(self) -> None:
        await self._cancel_transition()


def _names(sessions: list[DeviceSession]) -> str:
    names = sorted(s.device_id for s in sessions)
    return ", ".join(names[:12]) + (f" (+{len(names) - 12} more)" if len(names) > 12 else "") if names else "none"
