"""Application context shared by REST, WebSocket and background tasks."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .audit import AuditLogger
from .clock import MasterClock
from .config import Config
from .content import ContentStore
from .db import Database
from .devices import DeviceManager
from .joining import JoinDesk
from .security import LoginThrottle, SecretStore
from .show import ShowController


@dataclass
class ServerContext:
    cfg: Config
    db: Database
    clock: MasterClock
    secrets: SecretStore
    store: ContentStore
    devices: DeviceManager
    show: ShowController
    audit: AuditLogger
    throttle: LoginThrottle
    joining: JoinDesk = field(default_factory=JoinDesk)
    started_monotonic: float = field(default_factory=time.monotonic)


def build_context(cfg: Config) -> ServerContext:
    data = cfg.data_path
    data.mkdir(parents=True, exist_ok=True)
    db = Database(data / "fivedx.sqlite3")
    db.create_schema()
    clock = MasterClock()
    secrets = SecretStore(data)
    store = ContentStore(data / "content")
    audit = AuditLogger(db)
    devices = DeviceManager(cfg, db, clock)
    show = ShowController(cfg, db, clock, devices, audit, data / "show_state.json")
    throttle = LoginThrottle(cfg.security.login_max_failures, cfg.security.login_lockout_seconds)
    return ServerContext(cfg, db, clock, secrets, store, devices, show, audit, throttle)
