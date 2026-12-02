"""Authoritative LAN master clock.

The master clock is expressed in seconds. It is anchored to the wall clock once at
start-up and then advanced only by the monotonic clock, so it never jumps when the
system time is adjusted while the server runs. Values are comparable to Unix time,
which keeps scheduled timelines meaningful across a server restart.
"""

from __future__ import annotations

import time


class MasterClock:
    def __init__(self, anchor_wall: float | None = None) -> None:
        self._anchor_wall = time.time() if anchor_wall is None else anchor_wall
        self._anchor_mono = time.monotonic()

    def now(self) -> float:
        return self._anchor_wall + (time.monotonic() - self._anchor_mono)

    def uptime(self) -> float:
        return time.monotonic() - self._anchor_mono
