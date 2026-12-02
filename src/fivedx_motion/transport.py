"""Byte transports for the ESP32 link: UDP (Ethernet/Wi-Fi), serial (COBS framed; an ESP32 or an Arduino on
a USB cable), loopback (simulation)."""

from __future__ import annotations

import socket
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, urlparse

from .esp32_protocol import DEFAULT_UDP_PORT, PacketError, cobs_decode, cobs_encode
from .sim_esp32 import SimulatedEsp32


class TransportError(RuntimeError):
    pass


@dataclass(frozen=True)
class Board:
    """A kind of board on a USB cable: what its firmware's serial link needs."""

    name: str
    title: str
    baud: int
    settle_s: float       # after the port is opened, say nothing for this long
    models: str = ""      # which boards, for whoever chooses from a list


# An Arduino with an ATmega chip (UNO, Nano, Mega) restarts when a program opens its port, and its boot
# loader listens first: a Mega's never starts the firmware while bytes keep arriving. So the link stays
# silent until the firmware runs. 250000 baud is exact on a 16 MHz ATmega; 921600 is not possible there.
BOARDS = {
    "esp32": Board("esp32", "ESP32", 921600, 0.0),
    "arduino": Board("arduino", "Arduino", 250000, 2.0, "UNO, Nano, Mega 2560, Leonardo, Micro"),
}
DEFAULT_BOARD = "esp32"
MAX_SETTLE_S = 10.0


class Transport(ABC):
    @abstractmethod
    def open(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def send(self, packet: bytes) -> None: ...

    @abstractmethod
    def receive(self) -> list[bytes]:
        """All packets received since the last call (non-blocking)."""

    @abstractmethod
    def describe(self) -> str: ...


class UdpTransport(Transport):
    def __init__(self, host: str, port: int = DEFAULT_UDP_PORT, local_port: int = 0) -> None:
        self.host, self.port, self.local_port = host, port, local_port
        self.sock: socket.socket | None = None
        self.send_errors = 0

    def open(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0xB8)  # DSCP EF: low-latency on managed switches
        sock.bind(("0.0.0.0", self.local_port))
        sock.setblocking(False)
        self.sock = sock

    def close(self) -> None:
        if self.sock is not None:
            self.sock.close()
            self.sock = None

    def send(self, packet: bytes) -> None:
        if self.sock is None:
            raise TransportError("transport not open")
        try:
            self.sock.sendto(packet, (self.host, self.port))
        except OSError:
            self.send_errors += 1  # unreachable host etc.: reported through the link watchdog

    def receive(self) -> list[bytes]:
        out: list[bytes] = []
        if self.sock is None:
            return out
        while True:
            try:
                data, addr = self.sock.recvfrom(512)
            except (BlockingIOError, InterruptedError):
                return out
            except OSError:
                return out
            if addr[1] == self.port:
                out.append(data)

    def describe(self) -> str:
        return f"udp://{self.host}:{self.port}"


class SerialTransport(Transport):
    def __init__(self, device: str, baudrate: int = 921600, settle_s: float = 0.0, board: str = "",
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.device, self.baudrate = device, baudrate
        self.settle_s = settle_s      # after open(): nothing is sent, and what arrives is dropped, for this long
        self.board = board            # as the address said it ("": not said)
        self.clock = clock
        self.port: Any = None
        self._buf = bytearray()
        self._quiet_until = 0.0

    def open(self) -> None:
        try:
            import serial  # pyserial (optional: the extras "serial", "show" and "studio" bring it)
        except ImportError as exc:  # pragma: no cover - depends on installation
            raise TransportError("serial transport requires pyserial (pip install pyserial)") from exc
        try:        # one program per port: a second one would take half of the board's answers away
            self.port = serial.Serial(self.device, self.baudrate, timeout=0, write_timeout=0.05, exclusive=True)
        except (TypeError, ValueError):      # a pyserial or a kind of port without exclusive access
            self.port = serial.Serial(self.device, self.baudrate, timeout=0, write_timeout=0.05)
        except serial.SerialException as exc:
            if "exclusively lock" in str(exc):
                raise TransportError(f"{self.device} is in use by another program (the theatre's motion "
                                     "controller, a serial monitor): stop that first") from exc
            raise
        self._buf.clear()
        self._quiet_until = self.clock() + self.settle_s if self.settle_s > 0 else 0.0

    def settling(self) -> bool:
        """The board is still starting after open(): nothing is sent to it yet."""
        if self._quiet_until and self.clock() >= self._quiet_until:
            self._quiet_until = 0.0
        return bool(self._quiet_until)

    def close(self) -> None:
        if self.port is not None:
            self.port.close()
            self.port = None

    def send(self, packet: bytes) -> None:
        if self.port is None:
            raise TransportError("transport not open")
        if self.settling():
            return                      # the board's boot loader must not hear this
        self.port.write(cobs_encode(packet) + b"\x00")

    def receive(self) -> list[bytes]:
        if self.port is None:
            return []
        waiting = self.port.in_waiting
        if waiting:
            data = self.port.read(waiting)
            if self.settling():
                return []               # the end of an earlier session, or the boot loader: not for us
            self._buf += data
        return self.split_frames()

    def split_frames(self) -> list[bytes]:
        out: list[bytes] = []
        while True:
            idx = self._buf.find(0)
            if idx < 0:
                if len(self._buf) > 4096:
                    self._buf.clear()
                return out
            frame = bytes(self._buf[:idx])
            del self._buf[: idx + 1]
            if frame:
                try:
                    out.append(cobs_decode(frame))
                except PacketError:
                    out.append(b"")  # counted as invalid by the receiver

    def describe(self) -> str:
        board = f"board={self.board}&" if self.board else ""
        return f"serial://{self.device}?{board}baud={self.baudrate}"


class LoopbackTransport(Transport):
    """In-process link to a SimulatedEsp32 (used by the simulation driver)."""

    def __init__(self, device: SimulatedEsp32, clock: Callable[[], float] = time.monotonic) -> None:
        self.device = device
        self.clock = clock
        self._t0 = clock()

    def now_ms(self) -> int:
        return int((self.clock() - self._t0) * 1000)

    def open(self) -> None:
        pass

    def close(self) -> None:
        pass

    def send(self, packet: bytes) -> None:
        self.device.on_packet(packet, self.now_ms())

    def receive(self) -> list[bytes]:
        self.device.tick(self.now_ms())
        return self.device.take_outbox()

    def describe(self) -> str:
        return "simulation://in-process"


def serial_address(port: str, board: str = DEFAULT_BOARD) -> str:
    """The address of a board on a USB port: /dev/ttyACM0 or COM3, and the kind of board."""
    if board not in BOARDS:
        raise TransportError(f"unknown board {board!r} (use {' or '.join(BOARDS)})")
    port = port.strip()
    if not port:
        raise TransportError("no USB port given")
    return f"serial://{port}?board={board}"


def split_serial_address(address: str) -> tuple[str, str] | None:
    """(port, board) of a serial address that says nothing but those two - what a port and board picker can
    show and write back unchanged. ``None`` for every other address (a network address, a speed of its own)."""
    url = urlparse(address.strip())
    if url.scheme != "serial":
        return None
    query = parse_qs(url.query)
    board = query.pop("board", [""])[0].lower()
    baud = query.pop("baud", [""])[0]
    port = url.netloc + url.path
    if query or not port or board not in ("", *BOARDS):
        return None
    board = board or DEFAULT_BOARD
    if baud and baud != str(BOARDS[board].baud):
        return None
    return port, board


@dataclass(frozen=True)
class SerialPort:
    device: str           # /dev/ttyACM0, COM3
    description: str
    board: str            # "arduino", "esp32" or "": a guess from the USB maker's number, never more

    def label(self) -> str:
        return self.device if self.description in ("", "n/a", self.device) else f"{self.device}  -  {self.description}"


# USB makers' numbers: Arduino (0x2341, 0x2A03); Espressif (0x303A) and the CP210x of most ESP32 dev boards
# (0x10C4). A CH340 (0x1A86) or an FTDI chip sits on both kinds: no guess.
_USB_MAKERS = {0x2341: "arduino", 0x2A03: "arduino", 0x303A: "esp32", 0x10C4: "esp32"}


def _port_order(device: str) -> tuple[str, int]:
    digits = ""
    while device and device[-1].isdigit():
        device, digits = device[:-1], device[-1] + digits
    return device, int(digits or 0)


def list_serial_ports() -> list[SerialPort]:
    """The serial ports of this computer that a board can be on (USB ones first)."""
    try:
        from serial.tools import list_ports
    except ImportError as exc:  # pragma: no cover - depends on installation
        raise TransportError("listing USB ports requires pyserial (pip install pyserial)") from exc
    found = []
    for p in list_ports.comports():
        vid = getattr(p, "vid", None)
        found.append((vid is None, _port_order(str(p.device)),
                      SerialPort(str(p.device), str(p.description or ""), _USB_MAKERS.get(vid, "") if vid else "")))
    return [port for _usb, _order, port in sorted(found, key=lambda item: item[:2])]


def transport_from_address(address: str) -> Transport:
    """udp://host[:port] | serial:///dev/ttyUSB0 | serial://COM3, with ?board=esp32 (the default: 921600 baud)
    or ?board=arduino (250000 baud, and 2 s of silence after the port is opened); baud= and settle= (seconds)
    say otherwise."""
    url = urlparse(address)
    if url.scheme == "udp":
        if not url.hostname:
            raise TransportError(f"bad UDP address {address!r}")
        return UdpTransport(url.hostname, url.port or DEFAULT_UDP_PORT)
    if url.scheme == "serial":
        device = (url.netloc + url.path) or ""
        if not device:
            raise TransportError(f"bad serial address {address!r}")
        query = parse_qs(url.query)
        unknown = sorted(set(query) - {"board", "baud", "settle"})
        if unknown:
            raise TransportError(f"serial address {address!r}: unknown option {unknown[0]!r} (board, baud, settle)")
        name = query.get("board", [""])[0].lower()
        if name not in ("", *BOARDS):
            raise TransportError(f"serial address {address!r}: unknown board {name!r} (use {' or '.join(BOARDS)})")
        board = BOARDS[name or DEFAULT_BOARD]
        try:
            baud = int(query.get("baud", [str(board.baud)])[0])
            settle = float(query.get("settle", [str(board.settle_s)])[0])
        except ValueError:
            raise TransportError(f"serial address {address!r}: baud and settle must be numbers") from None
        if baud <= 0 or not 0.0 <= settle <= MAX_SETTLE_S:
            raise TransportError(f"serial address {address!r}: baud above 0, settle 0 to {MAX_SETTLE_S:g} seconds")
        return SerialTransport(device, baud, settle, name)
    raise TransportError(f"unsupported controller address {address!r} (use udp:// or serial://)")
