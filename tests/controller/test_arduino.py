"""An Arduino in place of the ESP32, on a USB cable (3.6.0): the address says the board, and the link keeps
to what an Arduino needs - 250000 baud, and silence while the board restarts after its port was opened.

The second half runs the Arduino firmware itself (``firmware/.../src/main_arduino.cpp``), built for this PC
behind a pseudo-terminal by ``test/host/arduino_sim.cpp``, which copies how the boards behave when their
port is opened. It needs Linux and g++.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import types
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from controller_helpers import ROOT, FakeClock
from fivedx_motion.cli import _connect
from fivedx_motion.cli import main as cli_main
from fivedx_motion.content_cache import MotionCache
from fivedx_motion.drivers import ActuatorCommand, Esp32Driver, LinkStatus, create_driver, park_strokes
from fivedx_motion.esp32_protocol import Command, CommandState, DeviceState, cobs_encode, encode_command
from fivedx_motion.platform_config import PlatformConfigError, load_platform_config
from fivedx_motion.runtime import Phase, PlatformRuntime
from fivedx_motion.sim_esp32 import GuardConfig, LinkGuard
from fivedx_motion.transport import (
    BOARDS,
    SerialPort,
    SerialTransport,
    TransportError,
    UdpTransport,
    list_serial_ports,
    serial_address,
    split_serial_address,
    transport_from_address,
)

ROTARY = ROOT / "config" / "platforms" / "example-rotary-6dof.toml"
FIRMWARE = ROOT / "firmware" / "esp32-actuator-bridge"


# ------------------------------------------------------------------------------------------ the address
def test_the_address_says_the_board() -> None:
    esp = transport_from_address("serial:///dev/ttyUSB0")
    assert isinstance(esp, SerialTransport)
    assert (esp.device, esp.baudrate, esp.settle_s, esp.board) == ("/dev/ttyUSB0", 921600, 0.0, "")
    old = transport_from_address("serial:///dev/ttyUSB0?baud=921600")           # the address of 3.5: unchanged
    assert isinstance(old, SerialTransport) and (old.baudrate, old.settle_s) == (921600, 0.0)
    assert old.describe() == "serial:///dev/ttyUSB0?baud=921600"
    named = transport_from_address("serial://COM3?board=esp32")
    assert isinstance(named, SerialTransport) and (named.device, named.baudrate, named.settle_s) == ("COM3", 921600, 0.0)

    uno = transport_from_address("serial:///dev/ttyACM0?board=arduino")
    assert isinstance(uno, SerialTransport)
    assert (uno.device, uno.baudrate, uno.settle_s, uno.board) == ("/dev/ttyACM0", 250000, 2.0, "arduino")
    assert uno.describe() == "serial:///dev/ttyACM0?board=arduino&baud=250000"
    win = transport_from_address("serial://COM7?board=Arduino")
    assert isinstance(win, SerialTransport) and (win.device, win.baudrate, win.settle_s) == ("COM7", 250000, 2.0)
    own = transport_from_address("serial:///dev/ttyACM0?board=arduino&baud=115200&settle=0")   # a Leonardo: no restart
    assert isinstance(own, SerialTransport) and (own.baudrate, own.settle_s) == (115200, 0.0)
    slow = transport_from_address("serial:///dev/ttyUSB0?settle=3.5")
    assert isinstance(slow, SerialTransport) and (slow.baudrate, slow.settle_s) == (921600, 3.5)

    assert isinstance(transport_from_address("udp://192.168.10.101:47000"), UdpTransport)
    for bad, why in (("serial:///dev/ttyACM0?board=ardiuno", "unknown board 'ardiuno'"),
                     ("serial:///dev/ttyACM0?bord=arduino", "unknown option 'bord'"),
                     ("serial:///dev/ttyACM0?board=arduino&baud=fast", "must be numbers"),
                     ("serial:///dev/ttyACM0?board=arduino&settle=60", "settle 0 to 10 seconds"),
                     ("serial:///dev/ttyACM0?baud=0", "baud above 0"),
                     ("serial://?board=arduino", "bad serial address")):
        with pytest.raises(TransportError, match=why):
            transport_from_address(bad)


def test_an_address_from_a_port_and_a_board_and_back() -> None:
    assert serial_address("/dev/ttyACM0", "arduino") == "serial:///dev/ttyACM0?board=arduino"
    assert serial_address(" COM3 ", "esp32") == "serial://COM3?board=esp32"
    assert serial_address("/dev/ttyUSB0") == "serial:///dev/ttyUSB0?board=esp32"
    for wrong in (("", "arduino"), ("COM3", "pico")):
        with pytest.raises(TransportError):
            serial_address(*wrong)
    for port in ("/dev/ttyACM0", "COM3", "/dev/serial/by-id/usb-Arduino__www.arduino.cc__0043_9573535-if00", "/dev/cu.usbmodem14101"):
        for board in BOARDS:
            address = serial_address(port, board)
            assert split_serial_address(address) == (port, board)
            transport = transport_from_address(address)
            assert isinstance(transport, SerialTransport)
            assert (transport.device, transport.baudrate, transport.settle_s) == (port, BOARDS[board].baud, BOARDS[board].settle_s)
    assert split_serial_address("serial:///dev/ttyUSB0?baud=921600") == ("/dev/ttyUSB0", "esp32")     # as 3.5 wrote it
    assert split_serial_address("serial:///dev/ttyUSB0") == ("/dev/ttyUSB0", "esp32")
    assert split_serial_address("serial://COM3?board=arduino&baud=250000") == ("COM3", "arduino")
    assert split_serial_address("serial://COM3?board=Arduino") == ("COM3", "arduino")
    for own in ("udp://192.168.10.101:47000", "", "serial:///dev/ttyUSB0?baud=460800", "serial://COM3?board=arduino&settle=0",
                "serial://COM3?board=arduino&baud=921600", "serial://COM3?board=pico", "serial://"):
        assert split_serial_address(own) is None           # a picker would lose something: shown as it is


class FakePort:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.args, self.kwargs = args, kwargs
        self.written: list[bytes] = []
        self.incoming = bytearray()

    @property
    def in_waiting(self) -> int:
        return len(self.incoming)

    def read(self, n: int) -> bytes:
        data, self.incoming = bytes(self.incoming[:n]), self.incoming[n:]
        return data

    def write(self, data: bytes) -> int:
        self.written.append(bytes(data))
        return len(data)

    def close(self) -> None:
        pass


@pytest.fixture
def fake_serial(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    module = types.ModuleType("serial")
    module.Serial = FakePort                               # type: ignore[attr-defined]
    module.SerialException = OSError                       # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "serial", module)
    return module


def _status_frame() -> bytes:
    board = LinkGuard(GuardConfig())
    from fivedx_motion.esp32_protocol import encode_status

    return cobs_encode(encode_status(board.status(0))) + b"\x00"


def test_an_arduino_is_left_alone_while_it_restarts(fake_serial: types.ModuleType) -> None:
    clock = FakeClock()
    link = transport_from_address("serial:///dev/ttyACM0?board=arduino")
    assert isinstance(link, SerialTransport)
    link.clock = clock
    link.open()
    port = link.port
    assert port.args == ("/dev/ttyACM0", 250000) and link.settling()
    link.send(b"command")
    port.incoming += b"\x07left over\x00"                  # the end of an earlier session, or a boot loader's text
    assert link.receive() == [] and port.in_waiting == 0 and port.written == []
    clock.advance(1.99)
    link.send(b"command")
    assert link.settling() and port.written == []
    clock.advance(0.02)                                    # 2 s after the port was opened
    assert not link.settling()
    link.send(b"command")
    assert port.written == [cobs_encode(b"command") + b"\x00"]
    port.incoming += _status_frame()
    assert len(link.receive()) == 1

    link.close()                                           # opened again: the board restarts again
    link.open()
    assert link.settling() and link.port is not port
    link.send(b"command")
    assert link.port.written == []


def test_an_esp32_is_spoken_to_at_once(fake_serial: types.ModuleType) -> None:
    for address in ("serial:///dev/ttyUSB0?baud=921600", "serial:///dev/ttyUSB0?board=esp32", "serial:///dev/ttyACM0?board=arduino&settle=0"):
        link = transport_from_address(address)
        assert isinstance(link, SerialTransport)
        link.open()
        assert not link.settling()
        link.send(b"command")
        link.port.incoming += _status_frame()
        assert link.port.written == [cobs_encode(b"command") + b"\x00"] and len(link.receive()) == 1


def test_the_driver_waits_for_an_arduino(fake_serial: types.ModuleType, tmp_path: Path) -> None:
    cfg = load_platform_config(ROTARY)
    for address, settle in (("serial:///dev/ttyUSB0?baud=921600", 0.0), ("serial:///dev/ttyACM0?board=arduino", 2.0)):
        clock = FakeClock()
        link = transport_from_address(address)
        assert isinstance(link, SerialTransport)
        link.clock = clock
        driver = Esp32Driver(link, 1, cfg.actuators.stroke, cfg.link_timeout_ms, clock, rotary=True)
        driver.open()
        assert driver.settle_s == settle
        clock.advance(0.9 + settle)                        # not a word from the board yet: it is starting
        assert driver.poll(clock()).device_state == "STARTING"
        clock.advance(0.2)
        assert driver.poll(clock()).device_state == "NO_REPLY"

        clock = FakeClock()                                # the show service gives it 3 s more than the silence
        link = transport_from_address(address)
        assert isinstance(link, SerialTransport)
        link.clock = clock
        driver = Esp32Driver(link, 1, cfg.actuators.stroke, cfg.link_timeout_ms, clock, rotary=True)
        driver.open()
        rt = PlatformRuntime(cfg, 100.0, MotionCache(tmp_path / f"cache-{settle}"), driver=driver, clock=clock)
        sent_at = []
        for _ in range(round((2.9 + settle) / 0.01)):
            clock.advance(0.01)
            rt.tick(clock())
            if link.port.written and not sent_at:
                sent_at.append(clock() - 1000.0)
        assert rt.phase == Phase.STARTING and rt.fault_reason == ""
        assert sent_at[0] == pytest.approx(settle + 0.01, abs=0.011)     # the first command, when the silence is over
        for _ in range(20):
            clock.advance(0.01)
            rt.tick(clock())
        assert rt.phase == Phase.FAULT and rt.fault_reason == "no reply from actuator controller"


class Silent:
    """A driver whose board never answers."""

    def __init__(self, settle_s: float) -> None:
        self.settle_s, self.sent = settle_s, 0

    def poll(self, now: float) -> LinkStatus:
        return LinkStatus(False, None, "STARTING", [], None, None)

    def send(self, command: ActuatorCommand) -> None:
        self.sent += 1


def test_the_commissioning_commands_wait_for_an_arduino(capsys: pytest.CaptureFixture[str]) -> None:
    cfg = load_platform_config(ROTARY)
    for settle in (0.0, 0.4):
        driver = Silent(settle)
        start = time.monotonic()
        assert _connect(driver, cfg, wait_s=0.2) is None
        assert 0.2 + settle <= time.monotonic() - start < 0.2 + settle + 2.0      # not before; on a busy computer, later
        assert "no reply from the actuator controller" in capsys.readouterr().err


def test_a_wrong_board_is_said_when_the_profile_is_read(tmp_path: Path) -> None:
    profile = tmp_path / "my-platform.toml"
    text = ROTARY.read_text(encoding="utf-8")
    for address in ("serial:///dev/ttyACM0?board=arduino", "serial://COM3?board=esp32", "udp://192.168.10.101:47000", ""):
        profile.write_text(re.sub(r'(?m)^address = "[^"]*"', f'address = "{address}"', text), encoding="utf-8")
        assert load_platform_config(profile).address == address
    profile.write_text(re.sub(r'(?m)^address = "[^"]*"', 'address = "serial:///dev/ttyACM0?board=ardiuno"', text), encoding="utf-8")
    with pytest.raises(PlatformConfigError, match="unknown board 'ardiuno' \\(use esp32 or arduino\\)"):
        load_platform_config(profile)
    assert cli_main(["check-platform", str(profile)]) != 0


# ------------------------------------------------------------------------------------------ the USB ports
def _ports(monkeypatch: pytest.MonkeyPatch, ports: list[tuple[str, str, int | None]]) -> None:
    from serial.tools import list_ports

    found = [types.SimpleNamespace(device=device, description=description, vid=vid) for device, description, vid in ports]
    monkeypatch.setattr(list_ports, "comports", lambda: found)


def test_the_usb_ports_and_what_is_on_them(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    pytest.importorskip("serial")
    _ports(monkeypatch, [("/dev/ttyS0", "n/a", None), ("/dev/ttyUSB10", "USB Serial", 0x1A86), ("/dev/ttyUSB2", "CP2102 USB to UART Bridge Controller", 0x10C4),
                         ("/dev/ttyACM0", "Arduino Uno", 0x2341), ("/dev/ttyACM1", "USB JTAG/serial debug unit", 0x303A)])
    assert list_serial_ports() == [
        SerialPort("/dev/ttyACM0", "Arduino Uno", "arduino"),
        SerialPort("/dev/ttyACM1", "USB JTAG/serial debug unit", "esp32"),
        SerialPort("/dev/ttyUSB2", "CP2102 USB to UART Bridge Controller", "esp32"),
        SerialPort("/dev/ttyUSB10", "USB Serial", ""),     # a CH340: on Arduino copies and on ESP32 boards alike
        SerialPort("/dev/ttyS0", "n/a", ""),               # not a USB port: last
    ]
    assert SerialPort("/dev/ttyACM0", "Arduino Uno", "arduino").label() == "/dev/ttyACM0  -  Arduino Uno"
    assert SerialPort("/dev/ttyS0", "n/a", "").label() == "/dev/ttyS0"

    assert cli_main(["ports"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[:2] == ["/dev/ttyACM0  -  Arduino Uno", '    address = "serial:///dev/ttyACM0?board=arduino"']
    at = out.index("/dev/ttyUSB10  -  USB Serial")
    assert out[at + 1:at + 3] == ['    address = "serial:///dev/ttyUSB10?board=esp32"    (if it is an ESP32)',
                                 '    address = "serial:///dev/ttyUSB10?board=arduino"    (if it is an Arduino)']

    _ports(monkeypatch, [])
    assert list_serial_ports() == [] and cli_main(["ports"]) == 0
    assert "no USB (serial) port found" in capsys.readouterr().out


# ------------------------------------------------------------------------------------------ the firmware's rules
def test_a_board_with_a_fast_clock() -> None:
    # the same steps as test_guard_fast_clock in the firmware's host tests
    for stale_ms, stale, accepted in ((100, 5, 2995), (0, 0, 3000)):
        g = LinkGuard(GuardConfig(stale_ms=stale_ms))
        count = 0
        for k in range(3000):                              # 30 s at 100 Hz; the board counts 10.05 ms for each
            now_ms = int(k * 10.05)
            count += g.handle(encode_command(Command(1, k + 1, 1_000_000 + 10_000 * k, CommandState.RUN, (1000,) * 6)), now_ms)
            g.update(now_ms, 0.01)
        assert (g.stale, count) == (stale, accepted) and g.state == DeviceState.RUNNING


# ------------------------------------------------------------------------------------------ the firmware itself
needs_sim = pytest.mark.skipif(not sys.platform.startswith("linux") or shutil.which("g++") is None,
                               reason="the Arduino firmware as a program for this PC needs Linux and g++")


@pytest.fixture(scope="session")
def arduino_sim(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """test/host/arduino_sim, built as its Makefile builds it - but not into the source tree."""
    pytest.importorskip("serial")
    out = tmp_path_factory.mktemp("arduino_sim")
    host, lib = FIRMWARE / "test" / "host", FIRMWARE / "lib" / "fivedx_link" / "src"
    include = [f"-I{host / 'arduino_host'}", f"-I{lib}", f"-I{FIRMWARE / 'include'}", "-DARDUINO=10819"]
    strict = ["-O2", "-Wall", "-Wextra", "-Werror", "-pedantic"]
    subprocess.run(["g++", "-std=gnu++11", *strict, *include, "-DFIVEDX_ESTOP_PIN=8", "-c", "-o", str(out / "arduino_main.o"),
                    str(FIRMWARE / "src" / "main_arduino.cpp")], check=True, timeout=300)
    subprocess.run(["g++", "-std=c++17", *strict, "-DFIVEDX_CRC_SMALL=1", *include, "-o", str(out / "arduino_sim"),
                    str(host / "arduino_sim.cpp"), str(host / "arduino_sim_speed.cpp"), str(out / "arduino_main.o"),
                    str(lib / "fivedx_link.cpp")], check=True, timeout=300)
    return out / "arduino_sim"


class ArduinoBoard:
    """The Arduino firmware as a program, and what it does with its servos."""

    def __init__(self, binary: Path, folder: Path, boot: str) -> None:
        self.device = str(folder / f"board-{boot}")
        self.proc = subprocess.Popen([str(binary), "--boot", boot, "--link", self.device], stdout=subprocess.PIPE, text=True)
        assert self.proc.stdout is not None
        first = self.proc.stdout.readline()
        assert first.startswith(f"arduino_sim: port {self.device} "), first
        self.events: list[tuple[int, str]] = []
        self.pulses: list[tuple[int, list[int]]] = []        # (milliseconds, six pulses)
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()
        self.wait("started")

    def _read(self) -> None:
        assert self.proc.stdout is not None
        try:
            for line in self.proc.stdout:
                kind, at, *rest = line.split()
                with self.lock:
                    if kind == "event":
                        self.events.append((int(at), " ".join(rest)))
                    elif kind == "pulse":
                        self.pulses.append((int(at), [int(x) for x in rest]))
        except ValueError:                                 # the pipe was closed under the reader: the board has gone
            pass

    def profile(self, folder: Path, options: str = "board=arduino") -> str:
        path = folder / f"platform-{len(list(folder.glob('platform-*.toml')))}.toml"
        path.write_text(re.sub(r'(?m)^address = "[^"]*"', f'address = "serial://{self.device}?{options}"',
                               ROTARY.read_text(encoding="utf-8")), encoding="utf-8")
        return str(path)

    def said(self, what: str) -> list[int]:
        with self.lock:
            return [at for at, text in self.events if text == what]

    def wait(self, what: str, count: int = 1, seconds: float = 5.0) -> int:
        end = time.monotonic() + seconds
        while len(self.said(what)) < count:
            assert time.monotonic() < end, (what, self.events)
            time.sleep(0.01)
        return self.said(what)[count - 1]

    def swing(self) -> list[int]:
        """How far each servo's pulse went since the last call (microseconds)."""
        return [max(col) - min(col) for col in zip(*(p for _at, p in self.take()), strict=True)]

    def take(self) -> list[tuple[int, list[int]]]:
        """The pulses since the last call, each with its time (the last one stays: the next stretch starts there)."""
        with self.lock:
            pulses, self.pulses = self.pulses, self.pulses[-1:]
        return pulses

    def now(self) -> list[int]:
        with self.lock:
            return list(self.pulses[-1][1])

    def rest(self, seconds: float = 3.0) -> None:
        """Wait until the servos are back in the middle (the board parks by itself when a program has gone)."""
        end = time.monotonic() + seconds
        while self.now() != [1500] * 6:
            assert time.monotonic() < end, self.now()
            time.sleep(0.01)

    def estop(self, pressed: bool) -> None:
        seen = len(self.said(f"estop {int(pressed)}"))
        self.proc.send_signal(signal.SIGUSR1 if pressed else signal.SIGUSR2)
        self.wait(f"estop {int(pressed)}", count=seen + 1)

    def close(self) -> None:
        self.proc.terminate()
        self.proc.wait(5.0)
        self.thread.join(2.0)
        if self.proc.stdout is not None:
            self.proc.stdout.close()


@pytest.fixture
def board(request: pytest.FixtureRequest, arduino_sim: Path, tmp_path: Path):  # type: ignore[no-untyped-def]
    made = ArduinoBoard(arduino_sim, tmp_path, getattr(request, "param", "mega"))
    yield made
    made.close()
    assert not os.path.lexists(made.device)                # the program takes its port's name away with it


@needs_sim
def test_the_first_test_on_an_arduino_mega(board: ArduinoBoard, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """docs/FIRST_TEST.md, steps 5 and 7, with a Mega 2560: each program's opening of the port restarts the board,
    and its boot loader never starts the firmware if it hears a byte in its first second."""
    profile = board.profile(tmp_path)
    assert board.now() == [1500] * 6                       # switched on: every servo in the middle of its travel
    assert cli_main(["nudge", "--platform", profile, "--actuator", "1", "--by", "15", "--hold", "0.2"]) == 0
    swing = board.swing()
    assert swing[0] == pytest.approx(167, abs=2) and max(swing[1:]) == 0      # 15 of 180 degrees: 167 of 2000 us
    assert board.said("hung") == [] and len(board.said("reset")) == 1
    assert board.said("first-byte")[0] - board.said("reset")[0] >= 1950      # 2 s of silence after the port was opened
    assert "servo 1: horn up 15.0 deg" in capsys.readouterr().out
    board.rest()

    assert cli_main(["nudge", "--platform", profile, "--actuator", "6", "--by", "-10", "--hold", "0.2"]) == 0
    swing = board.swing()
    assert swing[5] == pytest.approx(111, abs=2) and max(swing[:5]) == 0
    assert "servo 6: horn down 10.0 deg" in capsys.readouterr().out
    board.rest()

    assert cli_main(["pose", "--platform", profile, "--pose", "0,0,0.005,0,0,0", "--hold", "0.2"]) == 0
    assert min(board.swing()) > 110                        # 5 mm up: every horn about 12 degrees
    assert capsys.readouterr().out.count("reached") == 2
    board.rest()
    assert len(board.said("reset")) == 3 and board.said("hung") == [] and board.said("wrong-speed 921600") == []

    cfg = load_platform_config(profile)                    # the show service, in real time, on the same port
    driver = create_driver(cfg)
    driver.open()
    try:
        rt = PlatformRuntime(cfg, 100.0, MotionCache(tmp_path / "cache"), driver=driver)
        for _ in range(3):
            rt.clock.add(time.monotonic(), time.monotonic() + 50.0, time.monotonic() + 50.0, time.monotonic())
        phases = set()
        end = time.monotonic() + 3.5
        while time.monotonic() < end:
            rt.tick(time.monotonic())
            phases.add(rt.phase)
            time.sleep(0.01)
        assert Phase.FAULT not in phases and rt.phase == Phase.IDLE and rt.status()["state"] == "READY", rt.errors
        link = driver.poll(time.monotonic())
        assert link.connected and link.device_state == "RUNNING" and not link.faults
        assert link.counters["device_invalid"] == 0 and link.counters["device_stale"] == 0 and link.counters["status_invalid"] == 0
    finally:
        driver.close()
    board.rest()


@needs_sim
def test_why_the_silence_and_the_speed_matter(board: ArduinoBoard, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = load_platform_config(board.profile(tmp_path, "board=arduino&settle=0"))
    driver = create_driver(cfg)                            # spoken to at once: the Mega's boot loader takes it for an upload
    driver.open()
    try:
        assert _connect(driver, cfg, wait_s=1.5) is None
    finally:
        driver.close()
    assert len(board.said("hung")) == 1 and board.now() == [1500] * 6
    assert "no reply from the actuator controller" in capsys.readouterr().err

    cfg = load_platform_config(board.profile(tmp_path, "baud=921600&settle=2"))     # the ESP32's speed: nonsense both ways
    driver = create_driver(cfg)
    driver.open()
    try:
        assert _connect(driver, cfg, wait_s=1.0) is None
    finally:
        driver.close()
    assert board.said("wrong-speed 921600") and len(board.said("reset")) == 2 and len(board.said("hung")) == 1

    assert cli_main(["nudge", "--platform", board.profile(tmp_path), "--actuator", "2", "--by", "15", "--hold", "0.1"]) == 0
    assert board.swing()[1] == pytest.approx(167, abs=2)   # with board=arduino it is a board like any other again


@needs_sim
@pytest.mark.parametrize("board", ["uno", "none"], indirect=True)
def test_an_uno_and_a_leonardo(board: ArduinoBoard, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    leonardo = board.device.endswith("none")               # USB in its chip: not restarted by an open port
    profile = board.profile(tmp_path, "board=arduino&settle=0" if leonardo else "board=arduino")
    for actuator in (3, 4):
        assert cli_main(["nudge", "--platform", profile, "--actuator", str(actuator), "--by", "15", "--hold", "0.1"]) == 0
        swing = board.swing()
        assert swing[actuator - 1] == pytest.approx(167, abs=2) and sum(swing) == swing[actuator - 1]
        board.rest()
    assert len(board.said("reset")) == (0 if leonardo else 2) and board.said("hung") == []
    assert capsys.readouterr().out.count("back where it was") == 2

    board.estop(True)                                      # the e-stop input (pin 8 in this build)
    assert cli_main(["nudge", "--platform", profile, "--actuator", "1", "--by", "15", "--hold", "0.1"]) == 2
    assert "ESTOP_INPUT (its emergency-stop input is open)" in capsys.readouterr().err and max(board.swing()) == 0
    board.estop(False)
    assert cli_main(["nudge", "--platform", profile, "--actuator", "1", "--by", "15", "--hold", "0.1"]) == 0
    assert board.swing()[0] == pytest.approx(167, abs=2)


@needs_sim
@pytest.mark.parametrize("board", ["none"], indirect=True)
def test_the_board_parks_when_the_program_has_gone(board: ArduinoBoard, tmp_path: Path) -> None:
    cfg = load_platform_config(board.profile(tmp_path, "board=arduino&settle=0"))
    driver = create_driver(cfg)
    driver.open()
    try:
        assert _connect(driver, cfg) is not None
        target = park_strokes(cfg) + np.radians(30.0)
        end = time.monotonic() + 0.5
        while time.monotonic() < end:                      # 30 degrees up on every servo, and then not a word more
            driver.send(ActuatorCommand(CommandState.RUN, target, time.monotonic()))
            driver.poll(time.monotonic())
            time.sleep(0.01)
        assert driver.poll(time.monotonic()).device_state == "RUNNING"
        last_command = time.monotonic()
    finally:
        driver.close()
    board.rest()                                           # the watchdog (200 ms), then 60 degrees a second to the middle
    took = time.monotonic() - last_command
    pulses = board.take()
    values = [us for _at, p in pulses for us in p]
    assert max(values) == 1833 and min(values) == 1500     # 500 + 2000 * 120 / 180, and back to the middle
    top = max(n for n, (_at, p) in enumerate(pulses) if p == [1833] * 6)
    left = pulses[top + 1][0]                              # the first step down, by the board's own clock (ms)
    back = next(at for at, p in pulses[top + 1:] if p == [1500] * 6)
    assert 440 <= back - left <= 560                       # 30 degrees at 60 degrees a second
    assert took > 0.6                                      # never before the watchdog's 200 ms and the way back
