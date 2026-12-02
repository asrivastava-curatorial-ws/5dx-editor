from __future__ import annotations

import hashlib
import io
import json
import struct
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from fivedx_server import motionfile
from fivedx_server.app import create_app
from fivedx_server.config import Config
from fivedx_server.protocol import (
    PROTOCOL_VERSION,
    DeviceType,
    MsgType,
    decode,
    encode,
    make_message,
)
from fivedx_server.security import SecretStore, device_mac

FIXTURES = Path(__file__).parent / "fixtures"
ADMIN_PASSWORD = "admin-password-123"


def make_config(tmp_path: Path) -> Config:
    cfg = Config()
    cfg.server.data_dir = str(tmp_path / "data")
    cfg.server.log_format = "text"
    cfg.security.initial_admin_password = ADMIN_PASSWORD
    cfg.devices.heartbeat_interval_s = 0.5
    cfg.devices.offline_timeout_s = 2.0
    cfg.devices.expected_vr_players = 4
    cfg.devices.expected_platforms = 2
    cfg.playback.start_lead_s = 0.5
    cfg.playback.command_lead_s = 0.2
    cfg.playback.resume_lead_s = 0.3
    cfg.playback.prepare_timeout_s = 5.0
    cfg.playback.transition_gap_s = 0.1
    cfg.validate()
    return cfg


@pytest.fixture
def cfg(tmp_path: Path) -> Config:
    return make_config(tmp_path)


@pytest.fixture
def client(cfg: Config) -> Iterator[TestClient]:
    app = create_app(cfg)
    with TestClient(app) as c:
        yield c


def login(client: TestClient, username: str = "admin", password: str = ADMIN_PASSWORD) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def admin(client: TestClient) -> dict[str, str]:
    return login(client)


def add_user(client: TestClient, admin: dict[str, str], username: str, role: str) -> dict[str, str]:
    r = client.post(
        "/api/v1/users", headers=admin, json={"username": username, "password": "password-123", "role": role}
    )
    assert r.status_code == 201, r.text
    return login(client, username, "password-123")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def motion_bytes(
    programme_id: int, video: bytes, duration_s: float, rate: float = 100.0, amplitude: float = 0.02
) -> bytes:
    n = motionfile.expected_sample_count(duration_s, rate)
    t = np.arange(n) / rate
    samples = np.zeros((n, 6))
    env = np.sin(np.pi * t / duration_s) ** 2
    samples[:, 0] = amplitude * env * np.sin(2 * np.pi * 0.5 * t)
    samples[:, 4] = 0.5 * amplitude * env * np.sin(2 * np.pi * 0.3 * t)
    header = motionfile.build_header(
        programme_id=programme_id,
        duration_s=duration_s,
        sample_rate_hz=rate,
        video={"sha256": sha256(video), "filename": "test.mp4", "duration_s": duration_s},
        generation={"generator": "tests"},
        validation={"passed": True, "profile": "test"},
    )
    buf = io.BytesIO()
    motionfile.write_motion(buf, header, samples)
    return buf.getvalue()


def create_programme(
    client: TestClient,
    headers: dict[str, str],
    pid: int,
    video_name: str = "sample_a.mp4",
    duration_s: float = 3.0,
    publish: bool = True,
    motion_for: bytes | None = None,
) -> dict[str, Any]:
    r = client.post("/api/v1/programmes", headers=headers, json={"programme_id": pid, "name": f"Programme {pid}"})
    assert r.status_code == 201, r.text
    video = (FIXTURES / video_name).read_bytes()
    r = client.put(f"/api/v1/programmes/{pid}/video?filename={video_name}", headers=headers, content=video)
    assert r.status_code == 200, r.text
    motion = motion_bytes(pid, motion_for if motion_for is not None else video, duration_s)
    r = client.put(f"/api/v1/programmes/{pid}/motion?filename=p{pid}.motion", headers=headers, content=motion)
    assert r.status_code == 200, r.text
    if publish:
        r = client.post(f"/api/v1/programmes/{pid}/publish", headers=headers)
        assert r.status_code == 200, r.text
    return r.json()


class FakeDevice:
    """Minimal protocol client used by the tests (drives the real WebSocket endpoint)."""

    def __init__(self, client: TestClient, cfg: Config, device_id: str, device_type: DeviceType) -> None:
        self.client = client
        self.device_id = device_id
        self.device_type = device_type
        self.key = SecretStore(cfg.data_path).device_key(device_id)
        self.ctx = client.websocket_connect("/ws/v1/device")
        self.ws = self.ctx.__enter__()
        self.inbox: list[Any] = []
        self.closed = False

    def send(self, msg_type: MsgType, payload: dict[str, Any]) -> None:
        self.ws.send_text(encode(make_message(msg_type, payload)))

    def recv(self) -> Any:
        if self.inbox:
            return self.inbox.pop(0)
        return decode(self.ws.receive_text())

    def recv_until(self, msg_type: MsgType, limit: int = 30, where: Any = None) -> Any:
        skipped = []
        for _ in range(limit):
            env = decode(self.ws.receive_text()) if not self.inbox else self.inbox.pop(0)
            if env.type == msg_type and (where is None or where(env)):
                self.inbox = skipped + self.inbox
                return env
            if env.type == MsgType.HEARTBEAT:
                continue
            skipped.append(env)
        raise AssertionError(
            f"{self.device_id}: no {msg_type} within {limit} messages; got {[e.type for e in skipped]}"
        )

    def connect(self, mac_key: str | None = None) -> Any:
        self.send(
            MsgType.REGISTER,
            {
                "device_id": self.device_id,
                "device_type": str(self.device_type),
                "app_version": "1.0.0",
                "protocol_version": PROTOCOL_VERSION,
                "capabilities": {"test": True},
            },
        )
        challenge = self.recv()
        assert challenge.type == MsgType.AUTHENTICATE and challenge.payload["stage"] == "challenge"
        nonce = challenge.payload["nonce"]
        mac = device_mac(mac_key or self.key, self.device_id, nonce)
        self.send(MsgType.AUTHENTICATE, {"stage": "response", "device_id": self.device_id, "nonce": nonce, "mac": mac})
        return self.recv()

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            self.ctx.__exit__(None, None, None)
        except Exception:  # noqa: BLE001 - server may already have closed the socket
            pass


@pytest.fixture
def make_device(client: TestClient, cfg: Config) -> Iterator[Any]:
    created: list[FakeDevice] = []

    def factory(device_id: str, device_type: DeviceType) -> FakeDevice:
        dev = FakeDevice(client, cfg, device_id, device_type)
        created.append(dev)
        return dev

    yield factory
    for dev in created:
        dev.close()


def ogg_page(payload: bytes, granule: int, serial: int, seq: int, htype: int) -> bytes:
    segs = []
    remaining = len(payload)
    while remaining >= 255:
        segs.append(255)
        remaining -= 255
    segs.append(remaining)
    header = struct.pack("<4sBBqIIIB", b"OggS", 0, htype, granule, serial, seq, 0, len(segs))
    return header + bytes(segs) + payload


def synthetic_ogv(width: int, height: int, fps_num: int, fps_den: int, frames: int, kfgshift: int = 6) -> bytes:
    ident = bytearray(b"\x80theora")
    ident += bytes([3, 2, 1])
    ident += struct.pack(">HH", (width + 15) // 16, (height + 15) // 16)
    ident += width.to_bytes(3, "big") + height.to_bytes(3, "big") + bytes([0, 0])
    ident += struct.pack(">II", fps_num, fps_den)
    ident += (1).to_bytes(3, "big") + (1).to_bytes(3, "big")
    ident += bytes([0]) + (0).to_bytes(3, "big")
    qual = 48
    bits = (qual << 10) | (kfgshift << 5)
    ident += struct.pack(">H", bits)
    serial = 0x1234
    out = ogg_page(bytes(ident), 0, serial, 0, 0x02)
    out += ogg_page(b"\x81theora" + b"\x00" * 20, 0, serial, 1, 0)
    last_key = (frames // 30) * 30
    granule = (last_key << kfgshift) | (frames - last_key)
    out += ogg_page(b"\x00" * 100, granule, serial, 2, 0x04)
    return out


def json_dump(obj: Any) -> str:
    return json.dumps(obj, indent=1, default=str)
