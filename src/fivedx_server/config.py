"""Server configuration (TOML file + environment overrides)."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any

ENV_CONFIG = "FIVEDX_CONFIG"
ENV_DATA_DIR = "FIVEDX_DATA_DIR"


@dataclass
class ServerSection:
    host: str = "0.0.0.0"
    port: int = 8080
    data_dir: str = "./data"
    log_level: str = "INFO"
    log_format: str = "json"  # json | text
    log_file: str = ""  # optional; empty = stdout only
    public_base_url: str = ""  # informational; devices use the address they connected to


@dataclass
class SecuritySection:
    session_ttl_hours: float = 12.0
    login_max_failures: int = 5
    login_lockout_seconds: int = 300
    initial_admin_password: str = ""  # used only when no user exists; empty = random, written to data dir


@dataclass
class DevicesSection:
    heartbeat_interval_s: float = 1.0
    offline_timeout_s: float = 5.0
    expected_vr_players: int = 20
    expected_platforms: int = 20
    vr_prefix: str = "VR-"
    platform_prefix: str = "PLATFORM-"
    auto_register: bool = True  # unknown but correctly authenticated devices are added to the registry
    joining: bool = True  # players may ask to be let in (somebody has to say yes: the Editor's Theatre page)
    finder_port: int = 47830  # UDP: players that look for a theatre in this network are answered; 0 = not


@dataclass
class PlaybackSection:
    start_lead_s: float = 3.0
    command_lead_s: float = 0.5
    resume_lead_s: float = 1.0
    prepare_timeout_s: float = 120.0
    start_policy: str = "ready_devices"  # ready_devices | all_ready
    transition_gap_s: float = 3.0
    default_loop: bool = True


@dataclass
class ContentSection:
    max_upload_mb: int = 8192
    duration_tolerance_s: float = 0.25
    require_motion: bool = True
    motion_max_translation_m: float = 0.5
    motion_max_rotation_rad: float = 0.6
    # Which containers 5Dx Player can play on a headset, for each stereo mode.
    mono_containers: list[str] = field(default_factory=lambda: ["mp4", "ogv"])
    stereo_containers: list[str] = field(default_factory=lambda: ["mp4", "ogv"])


@dataclass
class Config:
    server: ServerSection = field(default_factory=ServerSection)
    security: SecuritySection = field(default_factory=SecuritySection)
    devices: DevicesSection = field(default_factory=DevicesSection)
    playback: PlaybackSection = field(default_factory=PlaybackSection)
    content: ContentSection = field(default_factory=ContentSection)
    source_path: str = ""

    @property
    def data_path(self) -> Path:
        return Path(self.server.data_dir).expanduser().resolve()

    def validate(self) -> None:
        if not (1 <= self.server.port <= 65535):
            raise ValueError("server.port must be 1-65535")
        if not (0 <= self.devices.finder_port <= 65535):
            raise ValueError("devices.finder_port must be 0-65535")
        if self.devices.offline_timeout_s <= self.devices.heartbeat_interval_s:
            raise ValueError("devices.offline_timeout_s must exceed heartbeat_interval_s")
        if self.playback.start_policy not in ("ready_devices", "all_ready"):
            raise ValueError("playback.start_policy must be ready_devices or all_ready")
        if self.playback.start_lead_s < 0.5:
            raise ValueError("playback.start_lead_s must be >= 0.5 s")
        if self.server.log_format not in ("json", "text"):
            raise ValueError("server.log_format must be json or text")
        if not (1 <= self.devices.expected_vr_players <= 99 and 1 <= self.devices.expected_platforms <= 99):
            raise ValueError("expected device counts must be 1-99")


def _apply(section: Any, values: dict[str, Any], prefix: str) -> None:
    known = {f.name: f for f in fields(section)}
    for key, value in values.items():
        if key not in known:
            raise ValueError(f"unknown configuration key {prefix}{key}")
        current = getattr(section, key)
        if isinstance(current, bool):
            if not isinstance(value, bool):
                raise ValueError(f"{prefix}{key} must be true/false")
        elif isinstance(current, float) and isinstance(value, int):
            value = float(value)
        elif isinstance(current, list):
            if not isinstance(value, list):
                raise ValueError(f"{prefix}{key} must be a list")
        elif type(current) is not type(value):
            raise ValueError(f"{prefix}{key} must be of type {type(current).__name__}")
        setattr(section, key, value)


def load_config(path: str | os.PathLike[str] | None = None) -> Config:
    cfg = Config()
    candidate = path or os.environ.get(ENV_CONFIG)
    if candidate:
        p = Path(candidate).expanduser()
        with p.open("rb") as fh:
            data = tomllib.load(fh)
        for name, values in data.items():
            if not hasattr(cfg, name) or not is_dataclass(getattr(cfg, name)):
                raise ValueError(f"unknown configuration section [{name}]")
            if not isinstance(values, dict):
                raise ValueError(f"[{name}] must be a table")
            _apply(getattr(cfg, name), values, f"{name}.")
        cfg.source_path = str(p.resolve())
    if os.environ.get(ENV_DATA_DIR):
        cfg.server.data_dir = os.environ[ENV_DATA_DIR]
    if os.environ.get("FIVEDX_PORT"):
        cfg.server.port = int(os.environ["FIVEDX_PORT"])
    if os.environ.get("FIVEDX_LOG_FORMAT"):
        cfg.server.log_format = os.environ["FIVEDX_LOG_FORMAT"]
    cfg.validate()
    return cfg
