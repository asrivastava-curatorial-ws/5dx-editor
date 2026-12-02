"""Live device sessions, registry persistence and heartbeat supervision."""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select

from .clock import MasterClock
from .config import Config
from .db import Database, Device, utcnow
from .protocol import DeviceType, ReadyPayload, RegisterPayload, encode

log = logging.getLogger(__name__)


@dataclass(eq=False)
class DeviceSession:
    device_id: str
    device_type: DeviceType
    ws: Any
    address: str
    app_version: str
    capabilities: dict[str, Any]
    session_id: str = field(default_factory=lambda: secrets.token_hex(8))
    content_token: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    connected_at: float = field(default_factory=time.monotonic)
    last_seen: float = field(default_factory=time.monotonic)
    status: dict[str, Any] = field(default_factory=dict)
    status_at: float = 0.0
    heartbeat_state: str = ""
    ready: dict[int, ReadyPayload] = field(default_factory=dict)
    errors: deque[str] = field(default_factory=lambda: deque(maxlen=10))
    closed: bool = False
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def send(self, message: dict[str, Any]) -> bool:
        if self.closed:
            return False
        try:
            async with self.send_lock:
                await asyncio.wait_for(self.ws.send_text(encode(message)), timeout=5.0)
            return True
        except Exception as exc:  # noqa: BLE001 - any transport failure means the session is gone
            log.warning("send failed", extra={"device_id": self.device_id, "error": str(exc)})
            self.closed = True
            return False

    def is_ready(self, programme_id: int, timeline_id: int) -> bool | None:
        r = self.ready.get(programme_id)
        if r is None or r.timeline_id != timeline_id:
            return None
        return r.ok

    def add_error(self, text: str) -> None:
        self.errors.append(f"{time.strftime('%H:%M:%S')} {text}"[:300])


class DeviceManager:
    def __init__(self, cfg: Config, db: Database, clock: MasterClock) -> None:
        self.cfg = cfg
        self.db = db
        self.clock = clock
        self.sessions: dict[str, DeviceSession] = {}
        self._tokens: dict[str, tuple[str, float]] = {}
        self._enabled: dict[str, bool] = {}
        self._labels: dict[str, str] = {}
        self._known: dict[str, str] = {}
        self._load_registry()

    def _load_registry(self) -> None:
        with self.db.session() as s:
            for dev in s.scalars(select(Device)):
                self._enabled[dev.id] = dev.enabled
                self._labels[dev.id] = dev.label
                self._known[dev.id] = dev.device_type

    # --------------------------------------------------------- registry
    def is_enabled(self, device_id: str) -> bool:
        return self._enabled.get(device_id, True)

    def is_known(self, device_id: str) -> bool:
        return device_id in self._known

    def record_registration(self, reg: RegisterPayload, address: str) -> None:
        with self.db.session() as s:
            dev = s.get(Device, reg.device_id)
            if dev is None:
                dev = Device(id=reg.device_id, device_type=str(reg.device_type), enabled=True, label="")
                s.add(dev)
            dev.device_type = str(reg.device_type)
            dev.app_version = reg.app_version
            dev.protocol_version = reg.protocol_version
            dev.capabilities = json.dumps(reg.capabilities)[:8000]
            dev.hardware = json.dumps(reg.hardware)[:4000]
            dev.last_seen = utcnow()
            dev.last_address = address
            self._enabled.setdefault(dev.id, bool(dev.enabled))
            self._labels[dev.id] = dev.label or ""
            self._known[dev.id] = dev.device_type

    def update_device(self, device_id: str, *, enabled: bool | None = None, label: str | None = None) -> bool:
        with self.db.session() as s:
            dev = s.get(Device, device_id)
            if dev is None:
                return False
            if enabled is not None:
                dev.enabled = enabled
                self._enabled[device_id] = enabled
            if label is not None:
                dev.label = label[:128]
                self._labels[device_id] = dev.label
        return True

    def forget_device(self, device_id: str) -> bool:
        with self.db.session() as s:
            dev = s.get(Device, device_id)
            if dev is None:
                return False
            s.delete(dev)
        self._enabled.pop(device_id, None)
        self._labels.pop(device_id, None)
        self._known.pop(device_id, None)
        return True

    def list_registry(self) -> list[dict[str, Any]]:
        out = []
        with self.db.session() as s:
            for dev in s.scalars(select(Device).order_by(Device.id)):
                sess = self.sessions.get(dev.id)
                out.append(
                    {
                        "device_id": dev.id,
                        "device_type": dev.device_type,
                        "label": dev.label,
                        "enabled": dev.enabled,
                        "app_version": dev.app_version,
                        "protocol_version": dev.protocol_version,
                        "capabilities": json.loads(dev.capabilities or "{}"),
                        "hardware": json.loads(dev.hardware or "{}"),
                        "first_seen": dev.first_seen.isoformat() + "Z" if dev.first_seen else None,
                        "last_seen": dev.last_seen.isoformat() + "Z" if dev.last_seen else None,
                        "last_address": dev.last_address,
                        "connection": "CONNECTED" if sess and not sess.closed else "OFFLINE",
                    }
                )
        return out

    # ---------------------------------------------------------- sessions
    def add(self, session: DeviceSession) -> DeviceSession | None:
        previous = self.sessions.get(session.device_id)
        self.sessions[session.device_id] = session
        self._tokens[session.content_token] = (session.device_id, float("inf"))
        return previous

    def remove(self, session: DeviceSession) -> None:
        session.closed = True
        if self.sessions.get(session.device_id) is session:
            del self.sessions[session.device_id]
        # keep the content token valid for a grace period so interrupted downloads can resume
        self._tokens[session.content_token] = (session.device_id, time.monotonic() + 3600)
        try:
            with self.db.session() as s:
                dev = s.get(Device, session.device_id)
                if dev is not None:
                    dev.last_seen = utcnow()
        except Exception:
            log.exception("could not persist last_seen")

    def touch(self, session: DeviceSession) -> None:
        session.last_seen = time.monotonic()

    def content_token_device(self, token: str) -> str | None:
        entry = self._tokens.get(token)
        if entry is None:
            return None
        device_id, valid_until = entry
        if time.monotonic() > valid_until:
            self._tokens.pop(token, None)
            return None
        return device_id

    def active(self, device_type: DeviceType | None = None) -> list[DeviceSession]:
        return [
            s
            for s in self.sessions.values()
            if not s.closed and self.is_enabled(s.device_id) and (device_type is None or s.device_type == device_type)
        ]

    async def broadcast(self, message: dict[str, Any], device_type: DeviceType | None = None) -> int:
        targets = self.active(device_type)
        results = await asyncio.gather(*(s.send(message) for s in targets), return_exceptions=True)
        return sum(1 for r in results if r is True)

    async def supervise(self) -> None:
        """Heartbeat supervision: close sessions that stopped talking."""
        timeout = self.cfg.devices.offline_timeout_s
        while True:
            await asyncio.sleep(min(0.5, timeout / 4))
            now = time.monotonic()
            for sess in list(self.sessions.values()):
                if now - sess.last_seen > timeout:
                    log.warning("device heartbeat timeout", extra={"device_id": sess.device_id})
                    sess.add_error("heartbeat timeout")
                    self.remove(sess)
                    try:
                        await sess.ws.close(code=4408)
                    except Exception:  # noqa: BLE001
                        pass
            expired = [t for t, (_d, until) in self._tokens.items() if until != float("inf") and now > until]
            for t in expired:
                self._tokens.pop(t, None)

    # ---------------------------------------------------------- snapshot
    def _expected_ids(self, prefix: str, count: int) -> list[str]:
        return [f"{prefix}{i:02d}" for i in range(1, count + 1)]

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        now = time.monotonic()
        vr_ids = self._expected_ids(self.cfg.devices.vr_prefix, self.cfg.devices.expected_vr_players)
        mc_ids = self._expected_ids(self.cfg.devices.platform_prefix, self.cfg.devices.expected_platforms)
        for dev_id, dtype in sorted(self._known.items()):
            target = vr_ids if dtype == DeviceType.VR_PLAYER else mc_ids
            if dev_id not in target:
                target.append(dev_id)
        for dev_id, sess in self.sessions.items():
            target = vr_ids if sess.device_type == DeviceType.VR_PLAYER else mc_ids
            if dev_id not in target:
                target.append(dev_id)
        return {
            "vr_players": [self._describe(d, DeviceType.VR_PLAYER, now) for d in vr_ids],
            "motion_platforms": [self._describe(d, DeviceType.MOTION_CONTROLLER, now) for d in mc_ids],
        }

    def _describe(self, device_id: str, dtype: DeviceType, now: float) -> dict[str, Any]:
        sess = self.sessions.get(device_id)
        enabled = self.is_enabled(device_id)
        base: dict[str, Any] = {
            "device_id": device_id,
            "device_type": str(dtype),
            "label": self._labels.get(device_id, ""),
            "enabled": enabled,
            "registered": device_id in self._known,
        }
        if sess is None or sess.closed:
            base.update(connection="OFFLINE", state="DISCONNECTED", errors=[])
            return base
        st = sess.status
        drift = st.get("drift_s")
        rtt = st.get("rtt_s")
        offset = st.get("clock_offset_s")
        base.update(
            connection="CONNECTED" if enabled else "DISABLED",
            state=str(st.get("state") or sess.heartbeat_state or "CONNECTED"),
            programme_id=st.get("programme_id"),
            timeline_id=st.get("timeline_id"),
            position_s=st.get("position_s"),
            expected_position_s=st.get("expected_position_s"),
            drift_ms=None if drift is None else round(float(drift) * 1000.0, 1),
            latency_ms=None if rtt is None else round(float(rtt) * 1000.0, 1),
            clock_offset_ms=None if offset is None else round(float(offset) * 1000.0, 1),
            last_heartbeat_s=round(now - sess.last_seen, 1),
            status_age_s=round(now - sess.status_at, 1) if sess.status_at else None,
            app_version=sess.app_version,
            address=sess.address,
            errors=list(sess.errors)[-5:] + [str(e) for e in st.get("errors", [])][-5:],
            details={
                k: v
                for k, v in st.items()
                if k
                not in (
                    "state",
                    "programme_id",
                    "timeline_id",
                    "position_s",
                    "expected_position_s",
                    "drift_s",
                    "rtt_s",
                    "clock_offset_s",
                    "errors",
                )
            },
        )
        return base
