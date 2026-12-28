"""Players that join by themselves: found by a question on the network, let in by a person.

A player asks everybody in its network "5DX?" (UDP, port 47830); this server answers with its name and
the port of its API. The player then asks to be let in and shows a four-digit code. The Theatre page of
5Dx Editor (or ``5dx theatre let-in``) lists the players that wait; once somebody has compared the code,
the player gets its name and its key, and connects like one that was given a setup file. No key leaves
the server before a person has said yes, and each is handed out once.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import re
import secrets
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger(__name__)

QUESTION = b"5DX?"
SERVICE = "5dx-theatre"
KEEP_S = 600.0           # a request nobody answers is forgotten after this, and so is one that was answered
MOST_WAITING = 20
CODE = re.compile(r"^\d{4}$")


class JoinError(ValueError):
    pass


@dataclass
class JoinRequest:
    code: str
    device: str
    app_version: str
    address: str
    asked_at: float
    id: str = field(default_factory=lambda: secrets.token_urlsafe(18))
    state: str = "waiting"            # waiting | accepted | refused
    client_id: str = ""


class JoinDesk:
    """The players that ask to be let in. Kept in memory only: a restart of the server forgets them."""

    def __init__(self, now: Callable[[], float] = time.monotonic) -> None:
        self._now = now
        self._lock = threading.Lock()
        self._requests: dict[str, JoinRequest] = {}

    def ask(self, code: str, device: str, app_version: str, address: str) -> JoinRequest:
        """A player asks. One that asks again (a new code) takes the place of its earlier request."""
        if not CODE.match(code):
            raise JoinError("the code must be four digits")
        with self._lock:
            self._tidy()
            for key in [k for k, r in self._requests.items()
                        if r.address == address and r.device == device and r.state == "waiting"]:
                del self._requests[key]
            if sum(r.state == "waiting" for r in self._requests.values()) >= MOST_WAITING:
                raise JoinError("too many players are waiting already")
            request = JoinRequest(code, device, app_version, address, self._now())
            self._requests[request.id] = request
            return request

    def get(self, request_id: str) -> JoinRequest | None:
        with self._lock:
            self._tidy()
            return self._requests.get(request_id)

    def waiting(self) -> list[JoinRequest]:
        """Those nobody has answered yet, the first that asked first."""
        with self._lock:
            self._tidy()
            return [r for r in self._requests.values() if r.state == "waiting"]

    def answer(self, request_id: str, client_id: str = "") -> JoinRequest:
        """Lets a player in under a name; without one it is refused."""
        with self._lock:
            self._tidy()
            request = self._requests.get(request_id)
            if request is None or request.state != "waiting":
                raise JoinError("this player is not waiting any more")
            request.state = "accepted" if client_id else "refused"
            request.client_id = client_id
            return request

    def drop(self, request_id: str) -> None:
        """The player has its answer, or does not want to join any more."""
        with self._lock:
            self._requests.pop(request_id, None)

    def age(self, request: JoinRequest) -> float:
        return self._now() - request.asked_at

    def _tidy(self) -> None:
        old = self._now() - KEEP_S
        for key in [k for k, r in self._requests.items() if r.asked_at < old]:
            del self._requests[key]


def free_name(taken: set[str], prefix: str = "VR-") -> str:
    """The first of VR-01, VR-02 .. that no player has."""
    return next(name for n in range(1, 1000) if (name := f"{prefix}{n:02d}") not in taken)


class Beacon(asyncio.DatagramProtocol):
    """Answers players that look for a theatre in their network."""

    def __init__(self, reply: dict[str, Any]) -> None:
        self.reply = json.dumps(reply, separators=(",", ":")).encode()
        self.transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport                      # type: ignore[assignment]

    def datagram_received(self, data: bytes, addr: tuple[str | Any, int]) -> None:
        if data.strip() != QUESTION or self.transport is None or not is_local(str(addr[0])):
            return
        self.transport.sendto(self.reply, addr)

    def error_received(self, exc: Exception) -> None:   # an answer that did not arrive (the player is gone)
        log.debug("beacon: %s", exc)


def is_local(address: str) -> bool:
    """Only a network of one's own is answered, never the Internet."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local


async def start_beacon(port: int, api_port: int, version: str, host: str = "0.0.0.0") -> asyncio.DatagramTransport | None:
    """None: the port is taken (another theatre on this computer answers for itself), or none is wanted."""
    if port <= 0:
        return None
    reply = {"service": SERVICE, "name": socket.gethostname(), "port": api_port, "version": version}
    try:
        transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
            lambda: Beacon(reply), local_addr=(host, port))
    except OSError as exc:
        log.warning("players cannot find this server by themselves (UDP port %d: %s); its address works", port, exc)
        return None
    return transport
