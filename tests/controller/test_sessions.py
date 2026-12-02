"""A board that kept running since an earlier session: the controller was restarted, the board was not.

The first test of a platform goes like this: ``nudge`` six times, a few poses, then the theatre - each a
program of its own, and the ESP32 stays switched on all the while. Each program counts its commands from
the start again, and the board has parked itself and latched TIMEOUT when the one before it ended.
"""

from __future__ import annotations

import re
import socket
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from controller_helpers import ROOT, FakeClock, run_for
from fivedx_motion.cli import _followed, _stopped
from fivedx_motion.cli import main as cli_main
from fivedx_motion.content_cache import MotionCache
from fivedx_motion.drivers import ActuatorCommand, Esp32Driver, LinkStatus, park_strokes, simulated_board
from fivedx_motion.esp32_protocol import Command, CommandState, DeviceState, Fault, decode_status, encode_command
from fivedx_motion.platform_config import PlatformConfig, load_platform_config
from fivedx_motion.runtime import RESET_PATIENCE, Phase, PlatformRuntime
from fivedx_motion.sim_esp32 import KEEP_ALIVE_MS, GuardConfig, LinkGuard, SimulatedEsp32, run_udp_server
from fivedx_motion.transport import LoopbackTransport

ROTARY = ROOT / "config" / "platforms" / "example-rotary-6dof.toml"


def _cmd(seq: int, ms: int, state: CommandState = CommandState.RUN, target: int = 200_000) -> bytes:
    return encode_command(Command(1, seq, ms * 1000, state, (target,) * 6))


# ------------------------------------------------------------------------------------------ the board
def test_the_board_opens_a_new_session_after_a_silence() -> None:
    # the same steps as test_guard_new_session in the firmware's host tests
    g = LinkGuard(GuardConfig(timeout_ms=100, park_speed_um_s=1_000_000))
    for k in range(50):                                   # the first session: 50 commands, 10 ms apart
        assert g.handle(_cmd(1000 + k, 10 * k), 10 * k)
        g.update(10 * k, 0.01)
    assert not g.handle(_cmd(1020, 495), 495) and g.seq.duplicate == 1       # inside a session an older number is refused
    for ms in range(491, 901):
        g.update(ms, 0.001)                               # the controller is gone
    assert g.faults & Fault.TIMEOUT and g.state == DeviceState.PARKED
    assert g.handle(_cmd(1, 900, CommandState.FAULT_RESET), 900)             # a new session: number 1 again
    assert g.faults == Fault.NONE and g.state == DeviceState.IDLE
    assert (g.seq.last, g.seq.lost, g.seq.duplicate) == (1, 0, 1)
    assert g.handle(_cmd(2, 910), 910) and g.state == DeviceState.RUNNING
    assert not g.handle(_cmd(2, 915), 915)                # ... and inside it duplicates are refused as before


def test_the_simulated_board_answers_as_the_firmware_does() -> None:
    sim = SimulatedEsp32(GuardConfig())
    sim.tick(0)
    sim.tick(500)
    assert sim.take_outbox() == []                        # nobody has spoken to it: nobody to answer
    assert not sim.on_packet(b"junk", 510) and sim.take_outbox() == []
    assert sim.on_packet(_cmd(5, 520), 520) and len(sim.take_outbox()) == 1  # an accepted command: one STATUS
    assert not sim.on_packet(_cmd(5, 530), 530) and sim.take_outbox() == []  # a refused one (a duplicate): none
    sim.tick(520 + KEEP_ALIVE_MS - 1)
    assert sim.take_outbox() == []
    sim.tick(520 + KEEP_ALIVE_MS)                         # the keep-alive STATUS, to whoever was accepted last
    (status,) = sim.take_outbox()
    assert decode_status(status).last_sequence == 5
    sim.silent = True
    sim.tick(2000)
    assert sim.take_outbox() == []


# ------------------------------------------------------------------------------------------ the driver
def _session(cfg: PlatformConfig, board: SimulatedEsp32, clock: FakeClock, t0: float | None = None,
             transport: type[LoopbackTransport] = LoopbackTransport) -> Esp32Driver:
    """A program that opens the link to the board (``t0``: the board's own clock goes on from the earlier one)."""
    link = transport(board, clock)
    if t0 is not None:
        link._t0 = t0
    driver = Esp32Driver(link, cfg.link_platform_id, cfg.actuators.stroke, cfg.link_timeout_ms, clock, cfg.control,
                         cfg.actuators.rotary)
    driver.open()
    return driver


def _send(driver: Esp32Driver, clock: FakeClock, seconds: float, state: CommandState, strokes: np.ndarray,
          base: float = 0.0) -> LinkStatus:
    link = driver.poll(clock())
    for _ in range(round(seconds * 100)):
        clock.advance(0.01)
        driver.send(ActuatorCommand(state, strokes, clock() + base))
        link = driver.poll(clock())
    return link


def _used_board(cfg: PlatformConfig, clock: FakeClock, monkeypatch: pytest.MonkeyPatch, firmware: str) -> tuple[SimulatedEsp32, float]:
    """A board after a first program has come and gone: 200 commands taken, then parked with TIMEOUT latched."""
    board = simulated_board(cfg)
    if firmware == "1.3":                                 # before 1.4 the board knew no new session
        monkeypatch.setattr(board.guard.seq, "restart", lambda: None)
    first = _session(cfg, board, clock)
    link = _send(first, clock, 2.0, CommandState.RUN, park_strokes(cfg))
    assert link.device_state == "RUNNING" and board.guard.received == 200 and first.resyncs == 0
    for _ in range(100):
        clock.advance(0.01)
        first.poll(clock())                               # the program has ended; the board's time goes on
    assert board.guard.faults & Fault.TIMEOUT and board.guard.state in (DeviceState.PARKING, DeviceState.PARKED)
    return board, first.transport._t0                     # type: ignore[attr-defined]


@pytest.mark.parametrize("firmware", ["1.3", "1.4"])
def test_a_restarted_program_is_heard_at_once(platform_cfg: PlatformConfig, monkeypatch: pytest.MonkeyPatch,
                                              firmware: str) -> None:
    clock = FakeClock()
    board, t0 = _used_board(platform_cfg, clock, monkeypatch, firmware)
    second = _session(platform_cfg, board, clock, t0)
    link = _send(second, clock, 0.3, CommandState.FAULT_RESET, park_strokes(platform_cfg))
    assert link.connected and not link.faults and board.guard.faults == Fault.NONE
    # 1.3: the board refuses the low numbers, its keep-alive STATUS says where it is, the driver goes on from there
    assert second.resyncs == (1 if firmware == "1.3" else 0) and link.counters["sequence_resyncs"] == second.resyncs
    assert board.guard.seq.duplicate <= KEEP_ALIVE_MS // 10 + 1 and board.guard.seq.lost == 0
    link = _send(second, clock, 0.5, CommandState.RUN, park_strokes(platform_cfg))
    assert link.device_state == "RUNNING" and second.resyncs <= 1
    assert board.guard.received >= 200 + 70


def test_a_driver_never_outbids_another_controller(platform_cfg: PlatformConfig, monkeypatch: pytest.MonkeyPatch) -> None:
    # two programs on one board (a mistake): the one that came first keeps its numbers once the board has
    # accepted one of its commands - it does not chase the numbers of the other
    clock = FakeClock()
    board = simulated_board(platform_cfg)
    monkeypatch.setattr(board.guard.seq, "restart", lambda: None)
    a = _session(platform_cfg, board, clock)
    _send(a, clock, 0.5, CommandState.RUN, park_strokes(platform_cfg))
    b = _session(platform_cfg, board, clock, a.transport._t0)   # type: ignore[attr-defined]
    b.sequence = 5000                                           # far ahead of the first
    b.send(ActuatorCommand(CommandState.RUN, park_strokes(platform_cfg), clock()))
    assert board.guard.seq.last == 5001
    _send(a, clock, 0.3, CommandState.RUN, park_strokes(platform_cfg))
    assert a.resyncs == 0 and a.sequence < 100 and board.guard.seq.last == 5001


# ------------------------------------------------------------------------------------------ the show service
class Slow(LoopbackTransport):
    """The board's answers take 60 ms on their way (a USB adapter passed on through a network)."""

    def __init__(self, device: SimulatedEsp32, clock: FakeClock) -> None:
        super().__init__(device, clock)
        self.waiting: list[tuple[float, bytes]] = []

    def receive(self) -> list[bytes]:
        now = self.clock()
        self.waiting += [(now + 0.06, packet) for packet in super().receive()]
        due = [packet for at, packet in self.waiting if at <= now]
        self.waiting = [(at, packet) for at, packet in self.waiting if at > now]
        return due


def _show_service(cfg: PlatformConfig, driver: Esp32Driver, tmp_path: Path, clock: FakeClock, master: float) -> PlatformRuntime:
    rt = PlatformRuntime(cfg, 100.0, MotionCache(tmp_path / "cache"), driver=driver, clock=clock)
    for _ in range(3):                                    # the server's clock: this computer's + master
        rt.clock.add(clock(), clock() + master, clock() + master, clock())
    return rt


@pytest.mark.parametrize("firmware", ["1.3", "1.4"])
@pytest.mark.parametrize("master", [5000.0, -900.0])     # the server's clock ahead of, or behind, the earlier program's
@pytest.mark.parametrize("transport", [LoopbackTransport, Slow])
def test_the_show_service_takes_over_a_board_that_kept_running(
    platform_cfg: PlatformConfig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, firmware: str, master: float,
    transport: type[LoopbackTransport],
) -> None:
    clock = FakeClock()
    board, t0 = _used_board(platform_cfg, clock, monkeypatch, firmware)
    rt = _show_service(platform_cfg, _session(platform_cfg, board, clock, t0, transport), tmp_path, clock, master)
    seen: list = []
    run_for(rt, clock, 1.0, seen)
    assert all(phase != Phase.FAULT for _t, _pose, phase in seen)            # the old TIMEOUT is reset, not reported
    assert rt.phase == Phase.IDLE and rt.status()["state"] == "READY" and not rt.errors
    assert board.guard.faults == Fault.NONE and board.guard.state == DeviceState.RUNNING


def test_a_fault_that_stays_is_reported_after_the_reset_was_tried(platform_cfg: PlatformConfig, tmp_path: Path,
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    clock = FakeClock()
    board, t0 = _used_board(platform_cfg, clock, monkeypatch, "1.4")
    board.guard.estop = True                              # the emergency stop is pressed: no reset clears that
    rt = _show_service(platform_cfg, _session(platform_cfg, board, clock, t0), tmp_path, clock, 5000.0)
    seen: list = []
    run_for(rt, clock, 1.0, seen)
    assert rt.phase == Phase.FAULT and "ESTOP_INPUT" in rt.fault_reason
    waited = sum(1 for _t, _pose, phase in seen if phase != Phase.FAULT)
    assert waited <= RESET_PATIENCE + 5                   # ... within a third of a second
    board.guard.estop = False
    rt.cmd_stop(1, rt.clock.master_time(clock()))         # the operator's Stop acknowledges the fault
    run_for(rt, clock, 6.0)
    assert rt.phase == Phase.STOPPED and board.guard.faults == Fault.NONE


# ------------------------------------------------------------------------------------------ nudge and pose
class Board:
    """A simulated servo board on UDP in a thread, as ``5dx controller esp32-sim`` runs it."""

    def __init__(self, cfg: PlatformConfig, port: int) -> None:
        self.sim = simulated_board(cfg, 200)
        self.stop = threading.Event()
        self.trace: list[np.ndarray] = []
        self.threads = [
            threading.Thread(target=run_udp_server, args=(port, self.sim.guard.cfg), daemon=True,
                             kwargs={"sim": self.sim, "stop": self.stop, "quiet": True, "bind": "127.0.0.1"}),
            threading.Thread(target=self._watch, daemon=True),
        ]
        for thread in self.threads:
            thread.start()

    def _watch(self) -> None:
        while not self.stop.is_set():
            self.trace.append(self.sim.guard.output.copy())
            time.sleep(0.004)

    def swing(self) -> np.ndarray:
        """How far each servo's signal went since the last call (degrees)."""
        trace, self.trace = np.array(self.trace), []
        return np.degrees(np.ptp(trace, axis=0) / 1e6)

    def wait(self, what, seconds: float = 3.0) -> None:  # type: ignore[no-untyped-def]
        end = time.monotonic() + seconds
        while not what():
            assert time.monotonic() < end
            time.sleep(0.01)

    def close(self) -> None:
        self.stop.set()
        for thread in self.threads:
            thread.join(2.0)


@pytest.fixture
def servo_board(tmp_path: Path):  # type: ignore[no-untyped-def]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    profile = tmp_path / "my-platform.toml"
    profile.write_text(re.sub(r'(?m)^address = "[^"]*"', f'address = "udp://127.0.0.1:{port}"', ROTARY.read_text(encoding="utf-8")),
                       encoding="utf-8")
    board = Board(load_platform_config(profile), port)
    yield board, str(profile)
    board.close()


def test_nudge_and_pose_one_after_the_other(servo_board, capsys: pytest.CaptureFixture[str]) -> None:  # type: ignore[no-untyped-def]
    board, profile = servo_board
    parked = lambda: bool(board.sim.guard.faults & Fault.TIMEOUT)                                  # noqa: E731
    assert cli_main(["nudge", "--platform", profile, "--actuator", "1", "--by", "15", "--hold", "0.2"]) == 0
    swing = board.swing()
    assert swing[0] == pytest.approx(15.0, abs=0.5) and float(np.max(swing[1:])) < 0.1
    board.wait(parked)                                    # the program has ended: the board parks and latches TIMEOUT
    board.swing()

    # the second program: its commands are numbered from 1 again, and the board holds the old fault
    assert cli_main(["nudge", "--platform", profile, "--actuator", "2", "--by", "-10", "--hold", "0.2"]) == 0
    swing = board.swing()
    assert swing[1] == pytest.approx(10.0, abs=0.5) and swing[0] < 0.1
    assert "servo 2: horn down 10.0 deg" in capsys.readouterr().out
    board.wait(parked)
    board.swing()

    assert cli_main(["pose", "--platform", profile, "--pose", "0,0,0.005,0,0,0", "--hold", "0.2"]) == 0
    assert float(np.min(board.swing())) > 10.0            # 5 mm up: every horn about 12 degrees
    out = capsys.readouterr().out
    assert out.count("reached") == 2 and "12.1, 12.1, 12.1, 12.1, 12.1, 12.1" in out
    board.wait(parked)
    board.swing()

    board.sim.guard.estop = True                          # a fault no reset clears: said, and nothing is sent to move
    board.wait(lambda: bool(board.sim.guard.faults & Fault.ESTOP_INPUT))
    assert cli_main(["nudge", "--platform", profile, "--actuator", "3", "--by", "15", "--hold", "0.2"]) == 2
    captured = capsys.readouterr()
    assert "reports a fault and does not move: " in captured.err and "ESTOP_INPUT (its emergency-stop input is open)" in captured.err
    assert "servo 3" not in captured.out and float(np.max(board.swing())) < 0.1


def test_what_the_commissioning_commands_say_of_a_board(capsys: pytest.CaptureFixture[str]) -> None:
    at = np.array([0.1, 0.1, 0.1])
    ok = LinkStatus(True, 5.0, "RUNNING", [], at, None)
    assert not _stopped(ok) and _followed(ok, at + 0.001, 0.005) and capsys.readouterr().err == ""
    assert _stopped(LinkStatus(False, 400.0, "RUNNING", [], at, None)) and "link lost" in capsys.readouterr().err
    assert _stopped(LinkStatus(True, 5.0, "FAULT", ["SUPPLY", "OUTPUT"], at, None))
    assert "stopped with a fault: SUPPLY, OUTPUT" in capsys.readouterr().err
    parked = LinkStatus(True, 5.0, "PARKED", [], at, None)
    assert not _followed(parked, at + 0.05, 0.005)        # sent 50 mm further, and it is still where it was
    assert "did not follow the commands (it says PARKED)" in capsys.readouterr().err
    assert _followed(LinkStatus(True, 5.0, "RUNNING", [], None, None), at, 0.005)   # a controller that reports nothing


# ------------------------------------------------------------------------------------------ over a serial port
class SerialBoard:
    """A simulated servo board behind a pseudo-terminal, as the firmware's serial builds are behind a USB
    port: COBS frames, a STATUS for every command it accepts and every 100 ms from the first one on - also
    while no program has the port open."""

    def __init__(self, cfg: PlatformConfig) -> None:
        import os
        import tty

        self.os = os
        self.master, self.slave = os.openpty()            # the slave stays open here: the "cable" stays plugged in
        tty.setraw(self.slave)
        os.set_blocking(self.master, False)
        self.device = os.ttyname(self.slave)
        self.sim = simulated_board(cfg, 200)
        self.stop = threading.Event()
        self.trace: list[np.ndarray] = []
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        import select

        from fivedx_motion.esp32_protocol import PacketError, cobs_decode, cobs_encode

        start, buffer = time.monotonic(), bytearray()
        while not self.stop.is_set():
            readable, _w, _x = select.select([self.master], [], [], 0.004)
            now_ms = int((time.monotonic() - start) * 1000)
            if readable:
                try:
                    buffer += self.os.read(self.master, 4096)
                except OSError:
                    pass
            while (end := buffer.find(0)) >= 0:
                frame, buffer = bytes(buffer[:end]), buffer[end + 1:]
                try:
                    self.sim.on_packet(cobs_decode(frame), now_ms)
                except PacketError:
                    self.sim.on_packet(b"", now_ms)
            self.sim.tick(now_ms)
            for packet in self.sim.take_outbox():
                try:
                    self.os.write(self.master, cobs_encode(packet) + b"\x00")
                except OSError:                           # nobody reads and the line is full: lost, as on a real one
                    pass
            self.trace.append(self.sim.guard.output.copy())

    def swing(self) -> np.ndarray:
        trace, self.trace = np.array(self.trace), []
        return np.degrees(np.ptp(trace, axis=0) / 1e6)

    def wait(self, what, seconds: float = 3.0) -> None:  # type: ignore[no-untyped-def]
        end = time.monotonic() + seconds
        while not what():
            assert time.monotonic() < end
            time.sleep(0.01)

    def close(self) -> None:
        self.stop.set()
        self.thread.join(2.0)
        self.os.close(self.master)
        self.os.close(self.slave)


@pytest.fixture
def serial_board(tmp_path: Path):  # type: ignore[no-untyped-def]
    pytest.importorskip("serial")
    cfg = load_platform_config(ROTARY)
    board = SerialBoard(cfg)
    profile = tmp_path / "my-platform.toml"
    profile.write_text(re.sub(r'(?m)^address = "[^"]*"', f'address = "serial://{board.device}?baud=921600"',
                              ROTARY.read_text(encoding="utf-8")), encoding="utf-8")
    yield board, str(profile)
    board.close()


posix = pytest.mark.skipif(not hasattr(__import__("os"), "openpty"), reason="needs a pseudo-terminal")


@posix
@pytest.mark.parametrize("firmware", ["1.3", "1.4"])
def test_the_first_test_over_the_usb_cable(serial_board, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
                                           capsys: pytest.CaptureFixture[str], firmware: str) -> None:
    """docs/FIRST_TEST.md, steps 5 and 7, on a board that is never reset in between: nudge, nudge, the show service."""
    board, profile = serial_board
    if firmware == "1.3":
        monkeypatch.setattr(board.sim.guard.seq, "restart", lambda: None)
    parked = lambda: bool(board.sim.guard.faults & Fault.TIMEOUT)                                  # noqa: E731
    assert cli_main(["nudge", "--platform", profile, "--actuator", "1", "--by", "15", "--hold", "0.2"]) == 0
    assert board.swing()[0] == pytest.approx(15.0, abs=0.5)
    board.wait(parked)
    board.swing()
    assert cli_main(["nudge", "--platform", profile, "--actuator", "6", "--by", "15", "--hold", "0.2"]) == 0
    swing = board.swing()
    assert swing[5] == pytest.approx(15.0, abs=0.5) and swing[0] < 0.1
    assert "servo 6: horn up 15.0 deg" in capsys.readouterr().out
    board.wait(parked)

    cfg = load_platform_config(profile)                   # the show service, in real time, on the same port
    from fivedx_motion.drivers import create_driver

    driver = create_driver(cfg)
    driver.open()
    try:
        rt = PlatformRuntime(cfg, 100.0, MotionCache(tmp_path / "cache"), driver=driver)
        for _ in range(3):
            rt.clock.add(time.monotonic(), time.monotonic() + 50.0, time.monotonic() + 50.0, time.monotonic())
        phases = set()
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            rt.tick(time.monotonic())
            phases.add(rt.phase)
            time.sleep(0.01)
        assert Phase.FAULT not in phases and rt.phase == Phase.IDLE and rt.status()["state"] == "READY", rt.errors
        assert board.sim.guard.faults == Fault.NONE and board.sim.guard.state == DeviceState.RUNNING
        # 1.3 is followed once. 1.4 needs no following - but this runs in real time: on a busy computer one of
        # the board's own STATUS packets (every 100 ms) can arrive before the first answer, and is followed too
        resyncs = driver.resyncs                                      # type: ignore[attr-defined]
        assert resyncs == 1 if firmware == "1.3" else resyncs <= 1
    finally:
        driver.close()


@posix
def test_a_serial_port_is_for_one_program(serial_board) -> None:  # type: ignore[no-untyped-def]
    from fivedx_motion.transport import SerialTransport, TransportError

    board, _profile = serial_board
    first, second = SerialTransport(board.device), SerialTransport(board.device)
    first.open()
    try:
        with pytest.raises(TransportError, match="in use by another program"):
            second.open()
    finally:
        first.close()
    second.open()                                         # free again once the first has gone
    second.close()
