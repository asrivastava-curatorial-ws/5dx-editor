#!/usr/bin/env python3
"""Simulated VR headsets for system tests of the Control Server (no headset hardware needed).

Every simulated headset is a complete 5dx/1 client: REGISTER / AUTHENTICATE with its
device key, TIME_SYNC, HEARTBEAT, MANIFEST prefetch with resumable, SHA-256-verified downloads,
PREPARE/READY, scheduled PLAY/RESTART/PAUSE/RESUME/STOP, SYNC, BLACK_SCREEN and STATUS. Its
playback rules are a line-by-line port of the Godot 5Dx Player (scripts/playback/timeline.gd,
sync_controller.gd, playback_controller.gd): start exactly at start_at on the estimated master
clock, drift correction by playback rate (max +-3 %) and a controlled seek above 250 ms.

What is simulated: the video decoder. Its position advances with the headset's *own* clock, which
is given a random offset and a frequency error of up to +-300 ppm, plus start/seek latencies. The
network adds 0-4 ms random delay per message. Because the simulator knows the true master clock
(same host), every STATUS also carries true_error_s = shown position - true timeline position,
which run_integration.py uses to measure real synchronisation, not just self-reported drift.

Fault injection (sent by run_integration.py):
  SIGUSR1  the headset named by --drop-device loses its network for --drop-seconds
  SIGUSR2  the decoder of --stall-device stalls for 0.6 s (exercises the hard resync)
The headset named by --interrupt-device aborts its first download half-way (exercises resume).
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import hmac
import json
import logging
import random
import signal
import statistics
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import websockets

PROTOCOL_ID = "5dx/1"
PROTOCOL_VERSION = "1.0.0"
APP_VERSION = "1.0.0-sim"
FRAME_S = 1.0 / 90.0  # headset frame period
log = logging.getLogger("sim-vr")


# ---------------------------------------------------------------------------- clocks
def true_master_offset(base_url: str, samples: int = 15) -> float:
    """Ground truth on the same host: server master time - time.monotonic()."""
    best: tuple[float, float] | None = None
    for _ in range(samples):
        t0 = time.monotonic()
        with urllib.request.urlopen(base_url + "/api/v1/time", timeout=5) as resp:
            master = float(json.loads(resp.read())["master_time"])
        t1 = time.monotonic()
        cand = (t1 - t0, master - (t0 + t1) / 2.0)
        if best is None or cand[0] < best[0]:
            best = cand
    assert best is not None
    return best[1]


@dataclass
class SimClock:
    """The headset's local monotonic clock: arbitrary origin and a frequency error."""

    base: float
    skew: float

    def local(self) -> float:
        return self.base + time.monotonic() * (1.0 + self.skew)

    def mono(self, local: float) -> float:
        return (local - self.base) / (1.0 + self.skew)


class ClockEstimator:
    """Port of scripts/net/clock_sync.gd (median of the 30 % lowest-RTT samples, LSQ drift)."""

    def __init__(self) -> None:
        self.samples: list[tuple[float, float, float]] = []
        self.offset = 0.0
        self.rtt = 0.0
        self.drift = 0.0
        self.ref = 0.0

    def synced(self) -> bool:
        return len(self.samples) >= 3

    def add(self, t0: float, t1: float, t2: float, t3: float) -> None:
        self.samples.append(((t0 + t3) / 2.0, ((t1 - t0) + (t2 - t3)) / 2.0, max(0.0, (t3 - t0) - (t2 - t1))))
        self.samples = self.samples[-64:]
        best = sorted(self.samples, key=lambda s: s[2])
        best = best[: min(len(best), max(3, int(len(best) * 0.3)))]
        self.offset = statistics.median(s[1] for s in best)
        self.rtt = statistics.median(s[2] for s in best)
        self.ref = statistics.median(s[0] for s in best)
        self.drift = 0.0
        xs = [s[0] for s in best]
        if len(best) >= 5 and max(xs) - min(xs) >= 5.0:
            mx = sum(xs) / len(xs)
            my = sum(s[1] for s in best) / len(best)
            sxx = sum((x - mx) ** 2 for x in xs)
            sxy = sum((s[0] - mx) * (s[1] - my) for s in best)
            if sxx > 0:
                self.drift = max(-500e-6, min(500e-6, sxy / sxx))
                self.offset = my
                self.ref = mx

    def master(self, local: float) -> float:
        return local + self.offset + self.drift * (local - self.ref)


# ---------------------------------------------------------------------------- timeline
def circular(a: float, b: float, period: float) -> float:
    if period <= 0:
        return a - b
    d = (a - b) % period
    return d - period if d >= period / 2 else d


@dataclass
class Timeline:
    """Port of scripts/playback/timeline.gd."""

    timeline_id: int = 0
    state: str = "IDLE"
    programme_id: int | None = None
    epoch: float | None = None
    position_s: float = 0.0
    duration_s: float = 0.0
    loop: bool = True
    start_at: float | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Timeline:
        return cls(
            timeline_id=int(d.get("timeline_id", 0)),
            state=str(d.get("state", "IDLE")),
            programme_id=d.get("programme_id"),
            epoch=d.get("epoch"),
            position_s=float(d.get("position_s", 0.0)),
            duration_s=float(d.get("duration_s", 0.0)),
            loop=bool(d.get("loop", True)),
            start_at=d.get("start_at"),
        )

    def start_time(self) -> float:
        return float(self.start_at if self.start_at is not None else (self.epoch or 0.0))

    def cue_position(self) -> float:
        if self.start_at is not None and self.epoch is not None:
            return min(max(self.start_at - self.epoch, 0.0), max(self.duration_s, 0.0))
        return 0.0

    def started(self, master: float) -> bool:
        return self.state == "PLAYING" and self.epoch is not None and master >= self.start_time()

    def position_at(self, master: float) -> float:
        if self.state == "PLAYING" and self.epoch is not None:
            p = master - self.epoch
            if p < 0:
                return p
            if self.duration_s > 0:
                return p % self.duration_s if self.loop else min(p, self.duration_s)
            return p
        return self.position_s

    def has_ended(self, master: float) -> bool:
        return (
            self.state == "PLAYING"
            and self.epoch is not None
            and not self.loop
            and self.duration_s > 0
            and master - self.epoch >= self.duration_s
        )


class DriftCorrector:
    """Port of scripts/playback/sync_controller.gd."""

    def __init__(self) -> None:
        self.deadband, self.gain, self.max_delta = 0.015, 0.5, 0.03
        self.hard, self.cooldown, self.seek_latency = 0.25, 5.0, 0.12
        self.rate = 1.0
        self.drift = 0.0
        self.filtered = 0.0
        self.resyncs = 0
        self._primed = False
        self._correcting = False
        self._over = 0
        self._last_resync = -1e9
        self._settle_until = -1e9
        self.force = False

    def reset(self) -> None:
        self.rate, self.drift, self.filtered = 1.0, 0.0, 0.0
        self._primed = self._correcting = False
        self._over = 0

    def settle(self, now: float, seconds: float = 0.6) -> None:
        self._settle_until = max(self._settle_until, now + seconds)
        self._primed = False
        self._over = 0

    def update(self, actual: float, expected: float, duration: float, loop: bool, now: float) -> tuple[str, float]:
        drift = circular(actual, expected, duration) if loop else actual - expected
        self.drift = drift
        if now < self._settle_until:
            return "none", 0.0
        if not self._primed:
            self.filtered, self._primed = drift, True
        else:
            self.filtered += 0.25 * (drift - self.filtered)
        seek_to = expected + self.seek_latency
        seek_to = seek_to % duration if loop and duration > 0 else min(max(seek_to, 0.0), duration)
        if self.force:
            self.force = False
            if abs(drift) > self.deadband:
                return self._resync(seek_to, now)
        self._over = self._over + 1 if abs(drift) > self.hard else 0
        if self._over >= 3 and now - self._last_resync >= self.cooldown:
            return self._resync(seek_to, now)
        if self._correcting and abs(self.filtered) < self.deadband / 2:
            self._correcting = False
        elif not self._correcting and abs(self.filtered) > self.deadband:
            self._correcting = True
        new_rate = (
            1.0 - max(-self.max_delta, min(self.max_delta, self.gain * self.filtered)) if self._correcting else 1.0
        )
        if abs(new_rate - self.rate) < 0.0005:
            return "none", 0.0
        self.rate = new_rate
        return "rate", new_rate

    def _resync(self, seek_to: float, now: float) -> tuple[str, float]:
        self.resyncs += 1
        self._last_resync = now
        self._over = 0
        self._correcting = False
        self.rate = 1.0
        self.settle(now)
        return "seek", seek_to


class SimDecoder:
    """Simulated decoder: the shown position advances with the headset's local clock."""

    def __init__(self, rng: random.Random, duration: float, loop: bool) -> None:
        self.duration, self.loop = duration, loop
        self.freq_error = rng.uniform(-80e-6, 80e-6)
        self.start_latency = rng.uniform(0.015, 0.045)
        self.seek_latency = rng.uniform(0.08, 0.16)
        self.playing = False
        self.rate = 1.0
        self._pos = 0.0
        self._anchor = 0.0  # local time from which _pos advances

    def position(self, now: float) -> float:
        p = self._pos
        if self.playing and now > self._anchor:
            p += (now - self._anchor) * self.rate * (1.0 + self.freq_error)
        if self.duration > 0:
            return p % self.duration if self.loop else min(p, self.duration)
        return p

    def _freeze(self, now: float) -> None:
        if self.playing and now > self._anchor:
            self._pos = self.position(now)
            self._anchor = now

    def play(self, now: float) -> None:
        if not self.playing:
            self._anchor = max(self._anchor, now + self.start_latency)
            self.playing = True

    def pause(self, now: float) -> None:
        self._freeze(now)
        self.playing = False

    def seek(self, pos: float, now: float) -> None:
        self._freeze(now)
        self._pos = pos
        self._anchor = now + self.seek_latency

    def set_rate(self, rate: float, now: float) -> None:
        self._freeze(now)
        self.rate = rate

    def stall(self, seconds: float, now: float) -> None:
        self._freeze(now)
        self._anchor = max(self._anchor, now) + seconds


# ---------------------------------------------------------------------------- headset
class SimHeadset:
    def __init__(
        self,
        device_id: str,
        key: str,
        ws_url: str,
        base_url: str,
        workdir: Path,
        rng: random.Random,
        true_offset: float,
        interrupt_download: bool,
    ) -> None:
        self.id, self.key, self.ws_url, self.base_url = device_id, key, ws_url, base_url
        self.rng = rng
        self.true_offset = true_offset
        self.clock = SimClock(base=rng.uniform(1000.0, 9000.0), skew=rng.uniform(-300e-6, 300e-6))
        self.est = ClockEstimator()
        self.cache = workdir / device_id / "media"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.interrupt_download = interrupt_download
        self.programmes: dict[int, dict[str, Any]] = {}
        self.timeline = Timeline()
        self.max_tid = -1
        self.pending: list[tuple[float, Timeline]] = []
        self.prepare: dict[str, Any] | None = None
        self.loaded: dict[str, Any] | None = None
        self.decoder: SimDecoder | None = None
        self.sync = DriftCorrector()
        self.state = "IDLE"
        self.black = False
        self.cue_target: float | None = None
        self.position = 0.0
        self.expected = 0.0
        self.true_error: float | None = None
        self.next_sample = 0.0
        self.last_start = -1e9
        self.starts = 0
        self.reconnects = 0
        self.download_resumes = 0
        self.downloaded: dict[str, Path] = {}
        self.downloading: dict[str, asyncio.Task[None]] = {}
        self.ws: Any = None
        self.token = ""
        self.offline_until = 0.0
        self.last_request_id: str | None = None
        self.stopped = asyncio.Event()
        self._background: set[asyncio.Future[Any]] = set()

    def _spawn(self, coro: Any) -> None:
        fut = asyncio.ensure_future(coro)
        self._background.add(fut)
        fut.add_done_callback(self._background.discard)

    # -------------------------------------------------------------- transport
    async def send(self, mtype: str, payload: dict[str, Any], request_id: str | None = None) -> None:
        ws = self.ws
        if ws is None:
            return
        msg = {
            "protocol": PROTOCOL_ID,
            "type": mtype,
            "id": uuid.uuid4().hex,
            "ts": self.clock.local(),
            "request_id": request_id,
            "payload": payload,
        }
        await asyncio.sleep(self.rng.uniform(0.0, 0.004))  # Wi-Fi-like jitter
        with contextlib.suppress(Exception):
            await ws.send(json.dumps(msg))

    async def run(self) -> None:
        await asyncio.gather(self._connection_loop(), self._playback_loop())

    async def _connection_loop(self) -> None:
        backoff = 1.0
        while not self.stopped.is_set():
            wait = self.offline_until - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                await self._session()
                backoff = 1.0
            except (TimeoutError, OSError, websockets.WebSocketException, KeyError, ValueError) as exc:
                log.debug("%s: connection lost: %s", self.id, exc)
            self.ws = None
            if self.stopped.is_set():
                return
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 10.0)

    async def _session(self) -> None:
        async with websockets.connect(self.ws_url, open_timeout=5, max_size=16 * 1024 * 1024) as ws:
            self.ws = ws
            await self.send(
                "REGISTER",
                {
                    "device_id": self.id,
                    "device_type": "vr_player",
                    "app_version": APP_VERSION,
                    "protocol_version": PROTOCOL_VERSION,
                    "capabilities": {"backend": "simulated", "formats": "all"},
                },
            )
            challenge = json.loads(await asyncio.wait_for(ws.recv(), 10))
            if challenge["type"] != "AUTHENTICATE":
                raise ValueError(f"unexpected {challenge['type']}: {challenge['payload']}")
            nonce = challenge["payload"]["nonce"]
            mac = hmac.new(self.key.encode(), f"{PROTOCOL_ID}|{self.id}|{nonce}".encode(), hashlib.sha256).hexdigest()
            t0 = self.clock.local()
            await self.send("AUTHENTICATE", {"stage": "response", "device_id": self.id, "nonce": nonce, "mac": mac})
            result = json.loads(await asyncio.wait_for(ws.recv(), 10))
            if result["type"] != "AUTHENTICATE" or result["payload"].get("stage") != "result":
                raise ValueError(f"authentication failed: {result['payload']}")
            t3 = self.clock.local()
            server_time = float(result["payload"]["server_time"])
            self.est.add(t0, server_time, server_time, t3)
            self.token = result["payload"]["content_token"]
            hb = float(result["payload"]["heartbeat_interval_s"])
            tasks = [
                asyncio.create_task(self._heartbeat(hb)),
                asyncio.create_task(self._time_sync()),
                asyncio.create_task(self._status()),
            ]
            try:
                async for raw in ws:
                    t3 = self.clock.local()
                    if time.monotonic() < self.offline_until:
                        await ws.close()
                        break
                    self._handle(json.loads(raw), t3)
            finally:
                for t in tasks:
                    t.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

    async def _heartbeat(self, interval: float) -> None:
        while True:
            await self.send(
                "HEARTBEAT",
                {
                    "state": self.state,
                    "programme_id": self.timeline.programme_id,
                    "uptime_s": round(time.monotonic(), 1),
                },
            )
            await asyncio.sleep(interval)

    async def _time_sync(self) -> None:
        for _ in range(8):
            await self.send("TIME_SYNC", {"t0": self.clock.local()})
            await asyncio.sleep(0.05)
        if self.reconnects or self.starts:
            await self.send("SYNC", {"reason": "reconnected"})
        while True:
            await asyncio.sleep(2.0)
            await self.send("TIME_SYNC", {"t0": self.clock.local()})

    async def _status(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            await self.send("STATUS", self.status())

    def drop_network(self, seconds: float) -> None:
        self.offline_until = time.monotonic() + seconds
        self.reconnects += 1
        if self.ws is not None:
            self._spawn(self.ws.close())

    # -------------------------------------------------------------- messages
    def _handle(self, msg: dict[str, Any], t3: float) -> None:
        mtype, p = msg["type"], msg["payload"]
        if msg.get("request_id"):
            self.last_request_id = msg["request_id"]
        if mtype == "TIME_SYNC":
            self.est.add(float(p["t0"]), float(p["t1"]), float(p["t2"]), t3)
        elif mtype == "MANIFEST":
            for prog in p["programmes"]:
                self.programmes[int(prog["programme_id"])] = prog
                self._download(prog["video"])
        elif mtype == "PREPARE":
            prog = p["programme"]
            self.programmes[int(prog["programme_id"])] = prog
            if int(p["timeline_id"]) >= self.max_tid:
                self.prepare = {"prog": prog, "tid": int(p["timeline_id"]), "rid": msg.get("request_id")}
                self._download(prog["video"])
        elif mtype in ("PLAY", "RESTART"):
            tid = int(p["timeline_id"])
            if tid >= self.max_tid:
                self._accept(tid)
                start = float(p["start_at"])
                pos = float(p.get("position_s", 0.0))
                self.timeline = Timeline(
                    tid,
                    "PLAYING",
                    int(p["programme_id"]),
                    start - pos,
                    pos,
                    float(p["duration_s"]),
                    bool(p.get("loop", True)),
                    start,
                )
                self.cue_target = None
                self.sync.reset()
        elif mtype == "PAUSE":
            tid = int(p["timeline_id"])
            if tid >= self.max_tid:
                self._accept(tid)
                self._schedule(
                    float(p["pause_at"]),
                    Timeline(
                        tid,
                        "PAUSED",
                        int(p["programme_id"]),
                        None,
                        float(p["position_s"]),
                        self.timeline.duration_s,
                        self.timeline.loop,
                    ),
                )
        elif mtype == "RESUME":
            tid = int(p["timeline_id"])
            if tid >= self.max_tid:
                self._accept(tid)
                pos, at = float(p["position_s"]), float(p["resume_at"])
                self.timeline = Timeline(
                    tid,
                    "PLAYING",
                    int(p["programme_id"]),
                    at - pos,
                    pos,
                    self.timeline.duration_s,
                    self.timeline.loop,
                    at,
                )
                self.cue_target = None
        elif mtype == "STOP":
            tid = int(p["timeline_id"])
            if tid >= self.max_tid:
                self._accept(tid)
                self._schedule(
                    float(p["stop_at"]),
                    Timeline(
                        tid,
                        "STOPPED",
                        self.timeline.programme_id,
                        None,
                        0.0,
                        self.timeline.duration_s,
                        self.timeline.loop,
                    ),
                )
        elif mtype == "SYNC":
            tl = Timeline.from_dict(p["timeline"])
            force = bool(p.get("force", False))
            self.black = bool(p.get("black_screen", self.black))
            if tl.timeline_id >= self.max_tid or force:
                same = (tl.timeline_id, tl.state, tl.programme_id) == (
                    self.timeline.timeline_id,
                    self.timeline.state,
                    self.timeline.programme_id,
                )
                self._accept(tl.timeline_id)
                self.pending.clear()
                if force or not same:
                    self.timeline = tl
                    self.cue_target = None
                if force:
                    self.sync.force = True
                    self._spawn(self._burst())
        elif mtype == "BLACK_SCREEN":
            self.black = bool(p["enabled"])

    async def _burst(self) -> None:
        for _ in range(5):
            await self.send("TIME_SYNC", {"t0": self.clock.local()})
            await asyncio.sleep(0.05)

    def _accept(self, tid: int) -> None:
        self.max_tid = max(self.max_tid, tid)
        self.pending = [(at, tl) for at, tl in self.pending if tl.timeline_id >= tid]

    def _schedule(self, at: float, tl: Timeline) -> None:
        self.pending.append((at, tl))
        self.pending.sort(key=lambda e: e[0])

    # -------------------------------------------------------------- media cache
    def _download(self, ref: dict[str, Any]) -> None:
        sha = ref["sha256"]
        if sha in self.downloaded or sha in self.downloading:
            return
        self.downloading[sha] = asyncio.ensure_future(self._fetch(ref))

    async def _fetch(self, ref: dict[str, Any]) -> None:
        sha = ref["sha256"]
        try:
            for attempt in range(5):
                try:
                    path = await asyncio.to_thread(self._fetch_blocking, ref, attempt)
                    self.downloaded[sha] = path
                    return
                except (OSError, ValueError) as exc:
                    log.info("%s: download %s attempt %d failed: %s", self.id, sha[:12], attempt + 1, exc)
                    await asyncio.sleep(1.0)
        finally:
            self.downloading.pop(sha, None)

    def _fetch_blocking(self, ref: dict[str, Any], attempt: int) -> Path:
        sha, size = ref["sha256"], int(ref["size"])
        final = self.cache / f"{sha}.{Path(ref.get('filename', 'video.bin')).suffix.lstrip('.') or 'bin'}"
        if final.exists() and final.stat().st_size == size:
            return final
        part = self.cache / f"{sha}.part"
        have = part.stat().st_size if part.exists() else 0
        h = hashlib.sha256()
        if have:
            h.update(part.read_bytes())
        req = urllib.request.Request(self.base_url + ref["url"], headers={"Authorization": f"Bearer {self.token}"})
        if have:
            req.add_header("Range", f"bytes={have}-")
        with urllib.request.urlopen(req, timeout=30) as resp:
            if have and resp.status == 206:
                self.download_resumes += 1
            elif have:
                have = 0
                h = hashlib.sha256()
            with part.open("ab" if have else "wb") as out:
                while chunk := resp.read(256 * 1024):
                    out.write(chunk)
                    h.update(chunk)
                    have += len(chunk)
                    if self.interrupt_download and attempt == 0 and have >= size // 2:
                        raise OSError("simulated network interruption during download")
        if have != size or h.hexdigest() != sha:
            part.unlink(missing_ok=True)
            raise ValueError(f"checksum/size mismatch for {sha[:12]}")
        part.replace(final)
        return final

    # -------------------------------------------------------------- playback (port of playback_controller.gd)
    async def _playback_loop(self) -> None:
        while not self.stopped.is_set():
            now = self.clock.local()
            master = self.est.master(now)
            while self.pending and self.pending[0][0] <= master:
                _, tl = self.pending.pop(0)
                if tl.timeline_id >= self.timeline.timeline_id:
                    self.timeline = tl
                    self.cue_target = None
            await self._process_prepare()
            self._ensure_programme()
            if self.est.synced():
                self._reconcile(master, now)
            await asyncio.sleep(FRAME_S)

    def _ensure_programme(self) -> None:
        tl = self.timeline
        if tl.programme_id is None or tl.state not in ("PLAYING", "PAUSED"):
            return
        if (self.loaded and self.loaded["programme_id"] == tl.programme_id) or self.prepare is not None:
            return
        if tl.programme_id in self.programmes:
            prog = self.programmes[tl.programme_id]
            self.prepare = {"prog": prog, "tid": tl.timeline_id, "rid": None}
            self._download(prog["video"])

    async def _process_prepare(self) -> None:
        if self.prepare is None:
            return
        prog = self.prepare["prog"]
        sha = prog["video"]["sha256"]
        if sha not in self.downloaded:
            return
        if not (self.loaded and self.loaded["sha"] == sha):
            self.loaded = {"programme_id": int(prog["programme_id"]), "sha": sha, "name": prog["name"]}
            self.decoder = SimDecoder(self.rng, float(prog["duration_s"]), bool(prog.get("loop", True)))
            self.cue_target = None
            self.sync.reset()
        await self.send(
            "READY",
            {
                "programme_id": int(prog["programme_id"]),
                "timeline_id": self.prepare["tid"],
                "ok": True,
                "detail": "",
                "video_sha256": sha,
            },
            self.prepare["rid"],
        )
        self.prepare = None

    def _reconcile(self, master: float, now: float) -> None:
        tl, dec = self.timeline, self.decoder
        self.true_error = None
        if dec is None or self.loaded is None or self.loaded["programme_id"] != tl.programme_id:
            if dec is not None:
                self._park(dec, now)
            self.state = "PREPARING" if self.prepare else ("STOPPED" if tl.state == "STOPPED" else "IDLE")
            return
        if tl.state == "PLAYING":
            if tl.has_ended(master):
                dec.pause(now)
                self.state = "ENDED"
            elif not tl.started(master):
                self.state = "SCHEDULED"
                if master < tl.start_time() - 0.03:
                    self._cue(dec, tl.cue_position(), now)
                elif not dec.playing:
                    self._start(dec, master, now)
            else:
                if dec.playing:
                    self._correct(dec, master, now)
                elif now - self.last_start >= 1.0:
                    self._start(dec, master, now)
                self.state = "PLAYING"
                true_master = time.monotonic() + self.true_offset  # ground truth (same host)
                self.true_error = (
                    circular(dec.position(now), tl.position_at(true_master), tl.duration_s)
                    if tl.loop
                    else dec.position(now) - tl.position_at(true_master)
                )
        elif tl.state == "PAUSED":
            self._cue(dec, tl.position_s, now)
            self.expected = tl.position_s
            self.state = "PAUSED"
        else:
            self._park(dec, now)
            self.state = "STOPPED" if tl.state == "STOPPED" else "READY"
        self.position = dec.position(now)

    def _cue(self, dec: SimDecoder, pos: float, now: float) -> None:
        if dec.playing:
            dec.pause(now)
        if self.cue_target is None or abs(self.cue_target - pos) > 0.0005:
            self.cue_target = pos
            if abs(dec.position(now) - pos) > 0.001:
                dec.seek(pos, now)

    def _park(self, dec: SimDecoder, now: float) -> None:
        if dec.playing:
            dec.pause(now)
        if self.cue_target != 0.0:
            self.cue_target = 0.0
            dec.seek(0.0, now)

    def _start(self, dec: SimDecoder, master: float, now: float) -> None:
        self.last_start = now
        self.starts += 1
        tl = self.timeline
        target = max(tl.position_at(master + 0.03), 0.0)
        off = circular(dec.position(now), target, tl.duration_s) if tl.loop else dec.position(now) - target
        if abs(off) > 0.08:
            seek_to = target + self.sync.seek_latency
            dec.seek(seek_to % tl.duration_s if tl.loop and tl.duration_s > 0 else seek_to, now)
        dec.set_rate(1.0, now)
        dec.play(now)
        self.cue_target = None
        self.sync.reset()
        self.sync.settle(now, 0.5)
        self.next_sample = now + 0.5

    def _correct(self, dec: SimDecoder, master: float, now: float) -> None:
        if now < self.next_sample:
            return
        self.next_sample = now + 0.1
        actual, expected = dec.position(now), self.timeline.position_at(master)
        self.position, self.expected = actual, expected
        action, value = self.sync.update(actual, expected, self.timeline.duration_s, self.timeline.loop, now)
        if action == "seek":
            dec.seek(value, now)
            dec.set_rate(1.0, now)
        elif action == "rate":
            dec.set_rate(value, now)

    def stall(self) -> None:
        if self.decoder is not None:
            self.decoder.stall(0.6, self.clock.local())

    def status(self) -> dict[str, Any]:
        playing = self.state == "PLAYING"
        true_clock = time.monotonic() + self.true_offset
        est_master = self.est.master(self.clock.local())
        return {
            "state": self.state,
            "programme_id": self.timeline.programme_id,
            "timeline_id": self.timeline.timeline_id,
            "position_s": round(self.position, 4),
            "expected_position_s": round(self.expected, 4),
            "drift_s": round(self.sync.filtered, 5) if playing else None,
            "clock_offset_s": round(self.est.offset, 6),
            "rtt_s": round(self.est.rtt, 6),
            "playback_rate": round(self.sync.rate, 4),
            "resync_count": self.sync.resyncs,
            "black_screen": self.black,
            "backend": "simulated",
            "video_sha256": self.loaded["sha"] if self.loaded else "",
            "true_error_s": None if self.true_error is None else round(self.true_error, 5),
            "true_clock_error_s": round(est_master - true_clock, 6),
            "start_count": self.starts,
            "reconnects": self.reconnects,
            "download_resumes": self.download_resumes,
            "cached": len(self.downloaded),
            "last_request_id": self.last_request_id,
            "app_version": APP_VERSION,
            "errors": [],
        }


async def main_async(args: argparse.Namespace) -> None:
    keys: dict[str, str] = {}
    for line in Path(args.keys).read_text().splitlines():
        if line.strip():
            dev, key = line.split()
            keys[dev] = key
    offset = await asyncio.to_thread(true_master_offset, args.base_url)
    rng = random.Random(args.seed)
    workdir = Path(args.workdir)
    headsets = [
        SimHeadset(
            f"VR-{i:02d}",
            keys[f"VR-{i:02d}"],
            args.ws_url,
            args.base_url,
            workdir,
            random.Random(rng.random()),
            offset,
            f"VR-{i:02d}" == args.interrupt_device,
        )
        for i in range(args.first, args.first + args.count)
    ]
    by_id = {h.id: h for h in headsets}
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    if args.drop_device in by_id:
        loop.add_signal_handler(signal.SIGUSR1, by_id[args.drop_device].drop_network, args.drop_seconds)
    if args.stall_device in by_id:
        loop.add_signal_handler(signal.SIGUSR2, by_id[args.stall_device].stall)
    tasks = [asyncio.create_task(h.run()) for h in headsets]
    await stop.wait()
    for h in headsets:
        h.stopped.set()
        if h.ws is not None:
            with contextlib.suppress(Exception):
                await h.ws.close()
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    summary = {h.id: h.status() for h in headsets}
    Path(workdir / "sim_vr_final_status.json").write_text(json.dumps(summary, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ws-url", required=True, help="ws://host:port/ws/v1/device")
    ap.add_argument("--base-url", required=True, help="http://host:port")
    ap.add_argument("--keys", required=True, help="file with '<device id> <device key>' lines")
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--seed", type=int, default=4)
    ap.add_argument("--drop-device", default="VR-05")
    ap.add_argument("--drop-seconds", type=float, default=4.0)
    ap.add_argument("--stall-device", default="VR-07")
    ap.add_argument("--interrupt-device", default="VR-03")
    ap.add_argument("--log-level", default="WARNING")
    args = ap.parse_args()
    logging.basicConfig(level=args.log_level, format="%(asctime)s sim-vr %(levelname)s %(message)s")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
