from __future__ import annotations

import io
import math

import numpy as np
import pytest

from fivedx_server import motionfile
from fivedx_server.clock import MasterClock
from fivedx_server.media_probe import ProbeError, probe_video
from fivedx_server.protocol import (
    PROTOCOL_ID,
    MsgType,
    ProtocolError,
    Timeline,
    TimelineState,
    check_version_compatible,
    decode,
    encode,
    loop_count,
    make_message,
    parse_payload,
    protocol_json_schema,
    timeline_position,
)
from server_helpers import FIXTURES, synthetic_ogv


def test_envelope_roundtrip_and_payload_validation() -> None:
    msg = make_message(MsgType.PLAY, {"programme_id": 3, "timeline_id": 7, "start_at": 172340.5, "duration_s": 60.0})
    env = decode(encode(msg))
    assert env.protocol == PROTOCOL_ID and env.type == MsgType.PLAY
    play = parse_payload(env, "s2c")
    assert play.programme_id == 3 and play.start_at == 172340.5 and play.loop is True


def test_unknown_protocol_and_bad_json_rejected() -> None:
    with pytest.raises(ProtocolError) as e1:
        decode('{"protocol": "5dx/2", "type": "PLAY", "id": "x", "ts": 0, "payload": {}}')
    assert e1.value.code == "UNSUPPORTED_PROTOCOL"
    with pytest.raises(ProtocolError):
        decode("{not json")
    with pytest.raises(ProtocolError):
        decode('{"protocol": "5dx/1", "type": "BOGUS", "id": "x", "ts": 0}')


def test_payload_direction_enforced() -> None:
    env = decode(encode(make_message(MsgType.PLAY, {"programme_id": 1})))
    with pytest.raises(ProtocolError):
        parse_payload(env, "c2s")  # devices may not send PLAY
    with pytest.raises(ProtocolError):
        parse_payload(env, "s2c")  # missing fields


def test_auth_discriminated_union() -> None:
    challenge = decode(
        encode(
            make_message(MsgType.AUTHENTICATE, {"stage": "challenge", "nonce": "ab" * 16, "server_version": "1.0.0"})
        )
    )
    assert parse_payload(challenge, "s2c").nonce == "ab" * 16
    result = decode(
        encode(
            make_message(
                MsgType.AUTHENTICATE,
                {
                    "stage": "result",
                    "session_id": "s",
                    "content_token": "t",
                    "heartbeat_interval_s": 1,
                    "offline_timeout_s": 5,
                    "server_version": "1.0.0",
                    "server_time": 1.0,
                },
            )
        )
    )
    assert parse_payload(result, "s2c").content_token == "t"


def test_version_compatibility() -> None:
    assert check_version_compatible("1.0.0") and check_version_compatible("1.4.2")
    assert not check_version_compatible("2.0.0") and not check_version_compatible("garbage")


def test_timeline_position_loops_and_schedules() -> None:
    assert timeline_position(TimelineState.PLAYING, 100.0, 0, 10.0, True, 95.0) == pytest.approx(-5.0)
    assert timeline_position(TimelineState.PLAYING, 100.0, 0, 10.0, True, 103.25) == pytest.approx(3.25)
    assert timeline_position(TimelineState.PLAYING, 100.0, 0, 10.0, True, 127.5) == pytest.approx(7.5)
    assert timeline_position(TimelineState.PLAYING, 100.0, 0, 10.0, False, 127.5) == pytest.approx(10.0)
    assert timeline_position(TimelineState.PAUSED, 100.0, 4.2, 10.0, True, 500.0) == pytest.approx(4.2)
    assert loop_count(100.0, 10.0, 127.5) == 2
    tl = Timeline(state=TimelineState.PLAYING, epoch=50.0, duration_s=20.0, loop=True)
    assert tl.position_at(95.0) == pytest.approx(5.0)


def test_schema_export_covers_all_message_types() -> None:
    schema = protocol_json_schema()
    names = set(schema["client_to_server"]) | set(schema["server_to_client"])
    assert {t.value for t in MsgType} <= names


def test_master_clock_is_monotonic_and_wall_anchored() -> None:
    clock = MasterClock(anchor_wall=1_000_000.0)
    a = clock.now()
    b = clock.now()
    assert 1_000_000.0 <= a <= b < 1_000_010.0


# ----------------------------------------------------------- motion file
def _samples(n: int = 301) -> np.ndarray:
    t = np.arange(n) / 100.0
    s = np.zeros((n, 6))
    s[:, 0] = 0.05 * np.sin(t)
    s[:, 5] = 0.1 * np.cos(t)
    return s


@pytest.mark.parametrize("compression", ["none", "zlib"])
def test_motion_roundtrip(compression: str) -> None:
    header = motionfile.build_header(
        programme_id=4, duration_s=3.0, sample_rate_hz=100.0, video={"sha256": "a" * 64}, generation={"x": 1}
    )
    buf = io.BytesIO()
    motionfile.write_motion(buf, header, _samples(), compression=compression)
    mf = motionfile.read_motion(io.BytesIO(buf.getvalue()))
    assert mf.programme_id == 4 and mf.sample_count == 301 and mf.video_sha256 == "a" * 64
    assert np.allclose(mf.samples, _samples(), atol=1e-6)
    assert mf.header["compression"] == compression
    assert (16 + len(buf.getvalue()[16:])) % 8 == 0 or compression == "zlib"


def test_motion_corruption_detected(tmp_path) -> None:
    header = motionfile.build_header(
        programme_id=1, duration_s=3.0, sample_rate_hz=100.0, video={"sha256": "b" * 64}, generation={}
    )
    path = tmp_path / "x.motion"
    motionfile.write_motion(path, header, _samples())
    data = bytearray(path.read_bytes())
    data[-10] ^= 0xFF
    with pytest.raises(motionfile.MotionFormatError, match="checksum"):
        motionfile.decode_motion(bytes(data))
    with pytest.raises(motionfile.MotionFormatError, match="magic"):
        motionfile.decode_motion(b"NOTMOTION" + bytes(data[9:]))
    with pytest.raises(motionfile.MotionFormatError):
        motionfile.decode_motion(bytes(data[:-24]))  # truncated block
    assert motionfile.read_header(path)["programme_id"] == 1


def test_motion_rejects_bad_rate_and_nan() -> None:
    bad = motionfile.build_header(programme_id=1, duration_s=1.0, sample_rate_hz=30.0, video={}, generation={})
    with pytest.raises(motionfile.MotionFormatError):
        motionfile.encode_motion(bad, _samples(101))
    good = motionfile.build_header(programme_id=1, duration_s=1.0, sample_rate_hz=100.0, video={}, generation={})
    s = _samples(101)
    s[5, 2] = math.nan
    with pytest.raises(motionfile.MotionFormatError):
        motionfile.encode_motion(good, s)


def test_sample_problems_reports_excess() -> None:
    s = _samples()
    s[10, 3] = 1.0
    assert motionfile.sample_problems(s, 100.0)
    assert not motionfile.sample_problems(_samples(), 100.0)


# ------------------------------------------------------------ media probe
def test_probe_mp4_fixture() -> None:
    info = probe_video(FIXTURES / "sample_a.mp4")
    assert info.container == "mp4" and info.width == 128 and info.height == 64
    assert info.duration_s == pytest.approx(3.0, abs=0.01) and info.frame_rate == pytest.approx(10.0)


def test_probe_synthetic_theora(tmp_path) -> None:
    path = tmp_path / "clip.ogv"
    path.write_bytes(synthetic_ogv(320, 160, 30, 1, frames=150))
    info = probe_video(path)
    assert (info.container, info.width, info.height) == ("ogv", 320, 160)
    assert info.duration_s == pytest.approx(5.0)


def test_probe_rejects_unknown_container_and_garbage(tmp_path) -> None:
    with pytest.raises(ProbeError):
        probe_video(tmp_path / "clip.mkv")
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00")
    with pytest.raises(ProbeError):
        probe_video(junk)
