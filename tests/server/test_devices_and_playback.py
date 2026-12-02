from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from fivedx_server.protocol import DeviceType, MsgType
from server_helpers import FakeDevice, create_programme


def _vr(make_device, n: int = 1) -> FakeDevice:
    return make_device(f"VR-{n:02d}", DeviceType.VR_PLAYER)


def _mc(make_device, n: int = 1) -> FakeDevice:
    return make_device(f"PLATFORM-{n:02d}", DeviceType.MOTION_CONTROLLER)


def test_device_registration_and_auth(client: TestClient, make_device, admin) -> None:
    dev = _vr(make_device)
    result = dev.connect()
    assert result.type == MsgType.AUTHENTICATE and result.payload["stage"] == "result"
    assert result.payload["heartbeat_interval_s"] == 0.5 and result.payload["content_token"]
    manifest = dev.recv_until(MsgType.MANIFEST)
    assert manifest.payload["programmes"] == []
    devices = client.get("/api/v1/devices", headers=admin).json()
    vr1 = devices["vr_players"][0]
    assert vr1["device_id"] == "VR-01" and vr1["connection"] == "CONNECTED"
    registry = client.get("/api/v1/devices/registry", headers=admin).json()
    assert registry[0]["device_id"] == "VR-01" and registry[0]["capabilities"] == {"test": True}
    dev.close()


def test_bad_device_key_rejected(client: TestClient, make_device, admin) -> None:
    dev = _vr(make_device, 2)
    reply = dev.connect(mac_key="0" * 40)
    assert reply.type == MsgType.ERROR and reply.payload["code"] == "AUTH_FAILED"
    dev.close()
    audit = client.get("/api/v1/audit?action=DEVICE_AUTH", headers=admin).json()
    assert audit["entries"][0]["result"] == "rejected"


def test_first_message_must_be_register(client: TestClient) -> None:
    with client.websocket_connect("/ws/v1/device") as ws:
        ws.send_text('{"protocol":"5dx/1","type":"STATUS","id":"1","ts":0,"payload":{"state":"x"}}')
        reply = ws.receive_json()
        assert reply["type"] == "ERROR" and reply["payload"]["code"] == "NOT_AUTHENTICATED"


def test_time_sync_heartbeat_and_status(client: TestClient, make_device, admin) -> None:
    dev = _mc(make_device)
    dev.connect()
    t0 = time.time()
    dev.send(MsgType.TIME_SYNC, {"t0": t0})
    reply = dev.recv_until(MsgType.TIME_SYNC)
    t3 = time.time()
    p = reply.payload
    assert p["t0"] == t0 and p["t1"] <= p["t2"]
    offset = ((p["t1"] - t0) + (p["t2"] - t3)) / 2
    rtt = (t3 - t0) - (p["t2"] - p["t1"])
    assert abs(offset) < 1.0 and 0 <= rtt < 1.0  # master clock is wall-anchored in tests
    dev.send(MsgType.HEARTBEAT, {"state": "READY", "uptime_s": 3})
    assert dev.recv_until(MsgType.HEARTBEAT).payload["server_time"] > 0
    dev.send(
        MsgType.STATUS,
        {
            "state": "RUNNING",
            "programme_id": 1,
            "position_s": 1.5,
            "drift_s": 0.004,
            "rtt_s": 0.002,
            "link": {"lost": 0},
        },
    )
    dev.send(MsgType.HEARTBEAT, {"state": "RUNNING"})
    dev.recv_until(MsgType.HEARTBEAT)
    plat = client.get("/api/v1/devices", headers=admin).json()["motion_platforms"][0]
    assert plat["state"] == "RUNNING" and plat["drift_ms"] == 4.0 and plat["latency_ms"] == 2.0
    assert plat["details"]["link"] == {"lost": 0}
    dev.close()


def test_heartbeat_timeout_marks_device_offline(client: TestClient, make_device, admin) -> None:
    dev = _vr(make_device, 3)
    dev.connect()
    deadline = time.time() + 6
    state = None
    while time.time() < deadline:
        state = client.get("/api/v1/devices", headers=admin).json()["vr_players"][2]["connection"]
        if state == "OFFLINE":
            break
        time.sleep(0.2)
    assert state == "OFFLINE"
    dev.close()


def test_disabled_device_is_refused(client: TestClient, make_device, admin) -> None:
    dev = _vr(make_device, 4)
    dev.connect()
    dev.close()
    assert client.patch("/api/v1/devices/VR-04", headers=admin, json={"enabled": False}).status_code == 200
    dev2 = _vr(make_device, 4)
    reply = dev2.connect()
    assert reply.type == MsgType.ERROR and reply.payload["code"] == "DEVICE_DISABLED"
    dev2.close()


def _prepare_and_ready(devices: list[FakeDevice], programme_id: int) -> int:
    timeline_id = -1
    for d in devices:
        prep = d.recv_until(MsgType.PREPARE)
        assert prep.payload["programme"]["programme_id"] == programme_id
        timeline_id = prep.payload["timeline_id"]
        d.send(MsgType.READY, {"programme_id": programme_id, "timeline_id": timeline_id, "ok": True})
    return timeline_id


def test_full_scheduled_playback_flow(client: TestClient, make_device, admin) -> None:
    create_programme(client, admin, 1)
    create_programme(client, admin, 2, video_name="sample_b.mp4", duration_s=4.0)
    devs = [_vr(make_device, 1), _vr(make_device, 2), _mc(make_device, 1)]
    for d in devs:
        d.connect()
        manifest = d.recv_until(MsgType.MANIFEST)
        assert [p["programme_id"] for p in manifest.payload["programmes"]] == [1, 2]
        asset = manifest.payload["programmes"][0]
        assert asset["video"]["url"].startswith("/content/v1/video/") and asset["motion"]["sample_rate_hz"] == 100.0

    r = client.post("/api/v1/playback/PLAY", headers=admin, json={"programme_id": 1})
    assert r.status_code == 200 and r.json()["result"] == "accepted"
    request_id = r.json()["request_id"]
    tl_id = _prepare_and_ready(devs, 1)
    plays = [d.recv_until(MsgType.PLAY) for d in devs]
    start_ats = {p.payload["start_at"] for p in plays}
    assert len(start_ats) == 1, "all devices must receive the same scheduled start"
    start_at = start_ats.pop()
    assert plays[0].payload["timeline_id"] == tl_id and plays[0].request_id == request_id
    state = client.get("/api/v1/playback/state", headers=admin).json()
    assert state["timeline"]["state"] == "PLAYING" and state["timeline"]["epoch"] == pytest.approx(start_at)
    assert start_at > state["server_time"] - 1.0

    # PAUSE / RESUME carry scheduled times and the frozen position
    time.sleep(start_at - state["server_time"] + 0.3)
    r = client.post("/api/v1/playback/PAUSE", headers=admin)
    assert r.status_code == 200, r.text
    pauses = [d.recv_until(MsgType.PAUSE) for d in devs]
    assert len({p.payload["position_s"] for p in pauses}) == 1 and pauses[0].payload["position_s"] > 0
    r = client.post("/api/v1/playback/RESUME", headers=admin)
    resumes = [d.recv_until(MsgType.RESUME) for d in devs]
    assert resumes[0].payload["position_s"] == pauses[0].payload["position_s"]
    st = client.get("/api/v1/playback/state", headers=admin).json()["timeline"]
    assert st["epoch"] == pytest.approx(resumes[0].payload["resume_at"] - resumes[0].payload["position_s"])

    # BLACK_SCREEN only to VR players
    client.post("/api/v1/playback/BLACK_SCREEN", headers=admin, json={"enabled": True})
    assert devs[0].recv_until(MsgType.BLACK_SCREEN).payload["enabled"] is True
    # SYNC ALL forces resync everywhere
    client.post("/api/v1/playback/SYNC", headers=admin)
    syncs = [d.recv_until(MsgType.SYNC, where=lambda e: e.payload["force"]) for d in devs]
    assert all(s.payload["force"] for s in syncs) and syncs[0].payload["black_screen"] is True
    assert devs[2].inbox == [] or all(e.type != MsgType.BLACK_SCREEN for e in devs[2].inbox)

    # programme switch: STOP old, PREPARE new, PLAY new with a common start
    r = client.post("/api/v1/playback/PLAY", headers=admin, json={"programme_id": 2})
    stops = [d.recv_until(MsgType.STOP) for d in devs]
    assert all(s.payload["programme_id"] == 1 for s in stops)
    _prepare_and_ready(devs, 2)
    plays2 = [d.recv_until(MsgType.PLAY) for d in devs]
    assert {p.payload["programme_id"] for p in plays2} == {2}
    assert len({p.payload["start_at"] for p in plays2}) == 1
    assert plays2[0].payload["duration_s"] == 4.0

    # RESTART and STOP
    client.post("/api/v1/playback/RESTART", headers=admin)
    assert all(d.recv_until(MsgType.RESTART).payload["programme_id"] == 2 for d in devs)
    client.post("/api/v1/playback/STOP", headers=admin)
    assert all(d.recv_until(MsgType.STOP).payload["programme_id"] == 2 for d in devs)

    audit = client.get("/api/v1/audit?action=PLAY&limit=20", headers=admin).json()["entries"]
    results = {(e["request_id"], e["result"]) for e in audit}
    assert (request_id, "accepted") in results and (request_id, "ok") in results
    for d in devs:
        d.close()


def test_late_joiner_receives_prepare_then_sync(client: TestClient, make_device, admin) -> None:
    create_programme(client, admin, 1)
    first = _vr(make_device, 1)
    first.connect()
    client.post("/api/v1/playback/PLAY", headers=admin, json={"programme_id": 1})
    _prepare_and_ready([first], 1)
    first.recv_until(MsgType.PLAY)

    late = _mc(make_device, 2)
    late.connect()
    late.recv_until(MsgType.MANIFEST)
    tl_id = _prepare_and_ready([late], 1)
    sync = late.recv_until(MsgType.SYNC)
    assert sync.payload["timeline"]["state"] == "PLAYING" and sync.payload["timeline"]["timeline_id"] == tl_id
    assert sync.payload["timeline"]["programme_id"] == 1
    first.close()
    late.close()


def test_play_unpublished_or_missing_programme_rejected(client: TestClient, admin) -> None:
    create_programme(client, admin, 7, publish=False)
    r = client.post("/api/v1/playback/PLAY", headers=admin, json={"programme_id": 7})
    assert r.status_code == 409 and "not published" in r.text
    assert client.post("/api/v1/playback/PLAY", headers=admin, json={"programme_id": 99}).status_code == 409
    assert client.post("/api/v1/playback/PAUSE", headers=admin).status_code == 409
    assert client.post("/api/v1/playback/RESTART", headers=admin).status_code == 409


def test_play_fails_cleanly_when_no_device_ready(client: TestClient, make_device, admin) -> None:
    create_programme(client, admin, 1)
    dev = _vr(make_device, 1)
    dev.connect()
    client.post("/api/v1/playback/PLAY", headers=admin, json={"programme_id": 1})
    prep = dev.recv_until(MsgType.PREPARE)
    dev.send(
        MsgType.READY,
        {"programme_id": 1, "timeline_id": prep.payload["timeline_id"], "ok": False, "detail": "checksum mismatch"},
    )
    stop = dev.recv_until(MsgType.STOP)
    assert stop.payload["programme_id"] == 1
    state = client.get("/api/v1/playback/state", headers=admin).json()
    assert state["timeline"]["state"] == "STOPPED" and "failed" in state["phase_detail"]
    dev.close()


def test_device_content_token_downloads(client: TestClient, make_device, admin) -> None:
    create_programme(client, admin, 1)
    dev = _vr(make_device, 1)
    token = dev.connect().payload["content_token"]
    asset = dev.recv_until(MsgType.MANIFEST).payload["programmes"][0]
    r = client.get(asset["motion"]["url"], headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and len(r.content) == asset["motion"]["size"]
    r = client.get(asset["video"]["url"] + f"?token={token}", headers={"Range": "bytes=0-9"})
    assert r.status_code == 206 and len(r.content) == 10
    dev.close()
