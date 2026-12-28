#!/usr/bin/env python3
"""End-to-end test of the theatre on one computer: the built-in Control Server, videos by code, a
Stewart platform on servo arms, the venue's effects on real DMX packets, simulated headsets.

    python integration/run_theatre_integration.py

What runs, as the processes a real theatre has:

    5dx theatre up                the Control Server and this computer's motion controller (two processes)
    5dx controller esp32-sim      the ESP32 of PLATFORM-01: a servo build with six simulated servos, reached
                                  over UDP - it counts in micro-radians of servo travel and says so
    a second esp32-sim            an ESP32 whose firmware is NOT a servo build, behind PLATFORM-02's servo profile
    integration/sim_vr_player.py  two headsets (VR-01, VR-02): the whole device protocol, downloads, playback
    a DMX node                    this script: it listens to the sACN packets for the venue of the example patch

Two programmes are made the way a user makes them: a test video, `5dx extract generate` against
the servo platform's profile with codes 1 and 2, `5dx theatre add`.

Checked: the profile of the servo platform is accepted and the motion made for it stays inside its
horn angles; the server takes both videos under their codes and the headsets fetch them; PLAY 1
starts the headsets together (their pictures within 40 ms of the server's clock) and the servo
platform moves (its servos use their range, no fault, nothing lost on the link); from the same start the
fans and the fog get their DMX, each earlier than the film by what its device needs, within 60 ms; "off"
darkens them in the middle of the show, which goes on; PAUSE holds, RESUME
goes on; PLAY 2 changes the video on every device; STOP ends the show; the board that is not a servo
build is reported as such and never moves; `5dx theatre down` leaves no process behind; no
errors in the logs.

Needs this package with the "studio" extra (for the test video). No hardware.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from run_effects_integration import ROOT, free_port, log, make_video, wait_for

from fivedx_fx import Cue, EffectsDocument
from fivedx_fx.dmx import parse_sacn
from fivedx_fx.embed import embed_into_motion
from fivedx_fx.patch import load_patch
from fivedx_motion import motionfile
from fivedx_motion.platform_config import load_platform_config
from fivedx_studio.theatre import Theatre

EXAMPLE = ROOT / "config" / "platforms" / "example-rotary-6dof.toml"
VENUE = ROOT / "config" / "effects" / "patch.example.toml"
WIND_AT, FOG_AT = 4.0, 9.0           # seconds of the film
HERE = Path(__file__).resolve().parent


def test_pattern(duration: float, rate: float, reach: np.ndarray) -> np.ndarray:
    """All six axes at once at different frequencies, up to 60 % of the platform's limits, easing in and out over 2 s."""
    n = motionfile.expected_sample_count(duration, rate)
    t = np.arange(n) / rate
    env = np.clip(t / 2.0, 0, 1) * np.clip((duration - t) / 2.0, 0, 1)
    env = env * env * (3 - 2 * env)
    s = np.zeros((n, 6))
    for k, hz in enumerate((0.31, 0.23, 0.5, 0.37, 0.27, 0.19)):
        s[:, k] = 0.6 * reach[k] * env * np.sin(2 * np.pi * hz * t)
    return s


class DmxNode:
    """The venue's DMX node: every sACN frame that arrives, with its time."""

    def __init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.port = int(self.sock.getsockname()[1])
        self.frames: list[tuple[float, int, bytes]] = []
        self.running = True
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self) -> None:
        while self.running:
            try:
                frame = parse_sacn(self.sock.recv(2000))
            except TimeoutError:
                continue
            except OSError:
                return
            if frame is not None:
                self.frames.append((time.time(), frame.universe, frame.data))

    def first(self, universe: int, channel: int, after: float) -> float | None:
        """When this channel went on."""
        return next((t for t, u, data in list(self.frames) if t >= after and u == universe and data[channel - 1] > 0), None)

    def lit(self, since: float) -> set[int]:
        return {u for t, u, data in list(self.frames) if t >= since and any(data)}

    def close(self) -> None:
        self.running = False
        self.sock.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--5dx", dest="fivedx", default=str(Path(sys.executable).with_name("5dx")), help="this product's command")
    ap.add_argument("--work", help="working directory (default: a temporary one, removed afterwards)")
    ap.add_argument("--report", help="write the result as JSON")
    args = ap.parse_args()
    work = Path(args.work).resolve() if args.work else Path(tempfile.mkdtemp(prefix="5dx-theatre-it-"))
    shutil.rmtree(work, ignore_errors=True)
    (work / "logs").mkdir(parents=True)
    folder = work / "theatre"
    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"ok": bool(ok), "check": name, "detail": detail})
        log(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))

    def tool(*cmd: str, ok: tuple[int, ...] = (0,)) -> str:
        res = subprocess.run([args.fivedx, *cmd], capture_output=True, text=True, check=False)
        if res.returncode not in ok:
            raise RuntimeError(f"5dx {' '.join(cmd[:4])} ... failed ({res.returncode}):\n{res.stdout[-1500:]}{res.stderr[-1500:]}")
        return res.stdout + res.stderr

    def theatre(*cmd: str, ok: tuple[int, ...] = (0,)) -> str:
        return tool("theatre", "-d", str(folder), *cmd, ok=ok)

    procs: list[subprocess.Popen[bytes]] = []

    def spawn(name: str, cmd: list[str]) -> subprocess.Popen[bytes]:
        out = (work / "logs" / f"{name}.log").open("ab")
        proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT)
        procs.append(proc)
        return proc

    th: Theatre | None = None
    node = DmxNode()
    try:
        log("1/7 the servo platform's profile and its board")
        ports = {"PLATFORM-01": free_port(socket.SOCK_DGRAM), "PLATFORM-02": free_port(socket.SOCK_DGRAM)}
        profiles = {}
        for pid, port in ports.items():
            text = re.sub(r'^address = "[^"]*"', f'address = "udp://127.0.0.1:{port}"', EXAMPLE.read_text(), count=1, flags=re.M)
            profiles[pid] = work / f"{pid.lower()}.toml"
            profiles[pid].write_text(text)
        said = tool("controller", "check-platform", str(profiles["PLATFORM-01"]))
        check("check-platform accepts the servo platform", "configuration OK" in said and "6 servo arms" in said,
              said.splitlines()[2].strip())
        spawn("board-servo", [args.fivedx, "controller", "esp32-sim", "--platform", str(profiles["PLATFORM-01"]),
                              "--port", str(ports["PLATFORM-01"])])
        spawn("board-not-servo", [args.fivedx, "controller", "esp32-sim", "--port", str(ports["PLATFORM-02"])])
        # commissioning, as docs/FIRST_TEST.md has it: one program after the other on a board that stays on.
        # Each counts its commands from 1 again, and finds the board parked with TIMEOUT from the one before.
        own = ("--platform", str(profiles["PLATFORM-01"]))
        said = tool("controller", "nudge", *own, "--actuator", "1", "--by", "15", "--hold", "0.3")
        again = tool("controller", "nudge", *own, "--actuator", "2", "--by", "15", "--hold", "0.3")
        check("`nudge` turns one servo and back - also the second program, on a board that kept running",
              "servo 1: horn up 15.0 deg" in said and "servo 2: horn up 15.0 deg" in again and "back where it was" in again,
              again.strip().replace("\n", "; "))
        said = tool("controller", "pose", *own, "--pose", "0,0,0.005,0,0,0", "--hold", "0.5")
        check("`pose` lifts the platform 5 mm and brings it back", said.count("reached") == 2, said.strip().splitlines()[0])

        log("2/7 two programmes, made for the servo platform")
        files = {}
        for code, seconds in ((1, 24.0), (2, 14.0)):
            video, motion = work / f"ride-{code}.mp4", work / f"ride-{code}.motion"
            make_video(video, seconds)
            tool("extract", "generate", str(video), "-o", str(motion), "--projection", "360", "--programme-id", str(code),
                 "--profile", str(profiles["PLATFORM-01"]), "-q")
            files[code] = (video, motion)
        info = tool("controller", "motion-info", str(files[1][1]), "--platform", str(profiles["PLATFORM-01"]))
        check("the motion extracted for the servo platform stays inside its horn angles",
              "0 samples outside position limits, 0 outside the horns' range" in info, info.strip().splitlines()[-1].strip())
        # the test video asks for little motion: for the show its motion is replaced by a pattern on all six axes
        limits = load_platform_config(profiles["PLATFORM-01"]).limits
        for _video, motion in files.values():
            mf = motionfile.read_motion(motion)
            seconds = float(mf.header["duration_s"])
            motionfile.write_motion(motion, mf.header, test_pattern(seconds, float(mf.header["sample_rate_hz"]), limits.position_max))
            doc = EffectsDocument(seconds)                 # ... and two effects at known moments of the film
            doc.new_track("wind").points = [(0.0, 0.0), (WIND_AT, 0.0), (WIND_AT + 0.01, 1.0), (seconds - 0.5, 1.0), (seconds, 0.0)]
            doc.new_track("fog").cues = [Cue(FOG_AT, 1.0)]
            embed_into_motion(motion, doc)
        info = tool("controller", "motion-info", str(files[1][1]), "--platform", str(profiles["PLATFORM-01"]))
        check("a test pattern at 60 % of every axis limit fits the servos too",
              "0 samples outside position limits, 0 outside the horns' range" in info, info.strip().splitlines()[-1].strip())

        log("3/7 the theatre: Control Server + this computer's motion controller")
        port = free_port()
        theatre("init", "--port", str(port), "--players", "2")
        theatre("platform", "--id", "PLATFORM-01", "--profile", str(profiles["PLATFORM-01"]))
        theatre("platform", "--id", "PLATFORM-02", "--profile", str(profiles["PLATFORM-02"]))
        venue = work / "venue.toml"
        venue.write_text(VENUE.read_text().replace("multicast = true", "multicast = false").replace("unicast = []", 'unicast = ["127.0.0.1"]')
                         .replace("[output.sacn]", f"[output.sacn]\nport = {node.port}"))
        said = theatre("effects", str(venue))
        check("`5dx theatre effects` takes the venue's patch", "venue.toml: 10 devices, sACN (E1.31)" in said, said.strip())
        said = theatre("up")
        th = Theatre(folder)
        client = th.client()
        check("`5dx theatre up` starts both processes", client.up() and bool(th.pid("server")) and bool(th.pid("controller")),
              said.splitlines()[1].strip())

        def device(name: str) -> dict[str, Any]:
            devices = client.devices()
            return next(d for d in devices["motion_platforms"] + devices["vr_players"] if d["device_id"] == name)

        wait_for(lambda: device("PLATFORM-01")["connection"] == "CONNECTED" and device("PLATFORM-01")["state"] == "READY", 30,
                 "the servo platform is ready")
        first = device("PLATFORM-01")
        check("the servo platform is ready: a servo build, and the TIMEOUT left by the commissioning programs is reset",
              not first["errors"], f"state {first['state']}")
        wait_for(lambda: any("servo build" in e for e in device("PLATFORM-02")["errors"]), 30, "the other board is reported")
        second = device("PLATFORM-02")
        check("a board that is not a servo build is reported, and its platform is not ready",
              second["state"] != "READY", f"{second['state']}: {second['errors'][-1][:90]}")

        log("4/7 videos by code")
        for code, (video, motion) in files.items():
            said = theatre("add", str(video), str(motion), "--title", f"Test ride {code}")
            check(f"video {code} is added under its code", f"video {code} \"Test ride {code}\" is ready" in said)
        listed = {p["programme_id"]: p for p in client.programmes()}
        check("the server lists both, published", sorted(listed) == [1, 2] and all(p["published"] for p in listed.values()),
              ", ".join(f"{c}: {p['duration_s']:.0f} s" for c, p in listed.items()))

        log("5/7 two headsets")
        keys = work / "keys.txt"
        players = th.player_files("127.0.0.1")
        keys.write_text("".join(f"{json.loads(p.read_text())['client_id']} {json.loads(p.read_text())['device_key']}\n"
                                for p in players))
        headsets = spawn("headsets", [sys.executable, str(HERE / "sim_vr_player.py"), "--ws-url", th.device_url(),
                                      "--base-url", th.base_url, "--keys", str(keys), "--workdir", str(work / "headsets"),
                                      "--count", "2", "--drop-device", "none", "--stall-device", "none",
                                      "--interrupt-device", "none"])
        (work / "headsets").mkdir(exist_ok=True)
        wait_for(lambda: all(device(n)["connection"] == "CONNECTED" for n in ("VR-01", "VR-02")), 30, "the headsets connect")
        check("the player setup files let the headsets in", True, ", ".join(p.name for p in players))

        log("6/7 the show: play 1, pause, resume, play 2, stop")
        dark = not node.lit(time.time() - 1.0) and len(node.frames) > 40
        check("before the show the node gets frames, and every device is off", dark, f"{len(node.frames)} frames")
        asked = time.time()
        said = theatre("play", "1")
        check("`5dx theatre play 1` is accepted", "PLAY: accepted" in said, said.strip())
        wait_for(lambda: client.state()["timeline"]["state"] == "PLAYING" and (client.state()["position_s"] or 0) > 2.0, 60,
                 "video 1 plays")
        vr = [device("VR-01"), device("VR-02")]
        errors = [abs(float(d["details"].get("true_error_s") or 9.0)) for d in vr]
        check("both headsets play video 1 within 40 ms of the server's clock",
              all(d["state"] == "PLAYING" and d["programme_id"] == 1 for d in vr) and max(errors) < 0.040,
              ", ".join(f"{d['device_id']} {e * 1000:+.1f} ms" for d, e in zip(vr, errors, strict=True)))
        peak = 0.0
        end = time.time() + 6.0
        while time.time() < end:
            peak = max(peak, float(device("PLATFORM-01")["details"].get("stroke_utilisation") or 0.0))
            time.sleep(0.2)
        plat = device("PLATFORM-01")
        link = plat["details"].get("link") or {}
        counters = link.get("counters") or link
        check("the servo platform plays it: its servos move inside their range, the link loses nothing",
              plat["programme_id"] == 1 and 0.3 < peak <= 1.0 and not plat["errors"] and counters.get("device_lost", 1) == 0
              and counters.get("status_received", 0) > 100,
              f"state {plat['state']}, peak servo use {peak * 100:.0f} %, {counters.get('status_received', 0)} status packets, "
              f"{counters.get('device_lost', '?')} lost")
        check("the board that is not a servo build was never moved", device("PLATFORM-02")["state"] != "PLAYING",
              device("PLATFORM-02")["state"])

        # when was each second of the film? The server's position, asked with the shortest way there and back
        def begun() -> float:
            tries = []
            for _ in range(15):
                t0 = time.time()
                position = float(client.state()["position_s"])
                t1 = time.time()
                tries.append((t1 - t0, (t0 + t1) / 2 - position))
            return min(tries)[1]

        start = begun()
        wait_for(lambda: time.time() - start > FOG_AT + 1.0, 30, "the fog's place in the film")
        patch = load_patch(venue)
        late = {}
        for name, at in (("wind", WIND_AT), ("fog", FOG_AT)):
            inst = next(i for i in patch.instances(["PLATFORM-01"]) if i.fixture.effect == name)
            on = node.first(inst.universe, min(inst.channels()), asked)
            late[name] = 9.0 if on is None else on - start - (at - inst.fixture.lead_s)
        check("from the same start the fans and the fog get their DMX, earlier than the film by what each needs",
              all(abs(v) < 0.060 for v in late.values()), ", ".join(f"{k} {v * 1000:+.0f} ms off its place" for k, v in late.items()))
        said = theatre("status")
        check("... and `5dx theatre status` says what is on", "They run with the film. Now: " in said and "wind" in said,
              next((x.strip() for x in said.splitlines() if x.startswith("  effects")), ""))
        switched = time.time()
        theatre("effects", "--off")
        off_at = time.time()
        time.sleep(0.6)
        lit = [t for t, _u, data in list(node.frames) if t > switched and any(data)]
        check("`5dx theatre effects --off` darkens the devices at once, and the show goes on",
              not node.lit(off_at + 0.15) and client.state()["timeline"]["state"] == "PLAYING" and device("VR-01")["state"] == "PLAYING"
              and device("PLATFORM-01")["state"] == "RUNNING",
              f"last light {max(0.0, max(lit, default=switched) - off_at) * 1000:.0f} ms after the command had ended")
        theatre("effects", "--on")
        wait_for(lambda: bool(node.lit(time.time() - 0.1)), 5, "the effects are on again")
        check("`--on` brings them back", True)
        theatre("pause")
        wait_for(lambda: client.state()["timeline"]["state"] == "PAUSED", 10, "pause")
        time.sleep(1.5)
        held = client.state()["position_s"]
        time.sleep(1.0)
        check("PAUSE holds the show", client.state()["position_s"] == held and device("VR-01")["state"] == "PAUSED",
              f"at {held:.2f} s")
        theatre("resume")
        wait_for(lambda: client.state()["timeline"]["state"] == "PLAYING" and device("VR-01")["state"] == "PLAYING", 15, "resume")
        check("RESUME goes on", True)
        theatre("play", "2")
        wait_for(lambda: client.state()["timeline"].get("programme_id") == 2 and client.state()["timeline"]["state"] == "PLAYING"
                 and (client.state()["position_s"] or 0) > 1.5, 60, "video 2 plays")
        now = [device(n) for n in ("VR-01", "VR-02", "PLATFORM-01")]
        check("PLAY 2 changes the video on the headsets and the platform", all(d["programme_id"] == 2 for d in now),
              ", ".join(f"{d['device_id']} {d['state']}" for d in now))
        said = theatre("status")
        check("`5dx theatre status` shows the show", "PLAYING video 2" in said and "PLATFORM-01  CONNECTED" in said)
        theatre("stop")
        wait_for(lambda: client.state()["timeline"]["state"] == "STOPPED" and device("VR-01")["state"] in ("READY", "STOPPED", "IDLE"),
                 20, "stop")
        time.sleep(0.5)
        check("STOP ends the show, and the devices are off", not node.lit(time.time() - 0.2), device("PLATFORM-01")["state"])

        log("7/7 switching off")
        headsets.send_signal(signal.SIGINT)
        headsets.wait(timeout=15)
        said = theatre("down")
        check("`5dx theatre down` stops both", "controller, server" in said and not client.up()
              and th.pid("server") is None and th.pid("controller") is None, said.strip())
        bad = []
        for name in ("server", "controller"):
            text = (folder / "logs" / f"{name}.log").read_text(errors="replace")
            bad += [f"{name}: {line[:140]}" for line in text.splitlines()
                    if re.search(r"\b(ERROR|CRITICAL|Traceback)\b", line) and "servo build" not in line]
        check("no errors in the server's and the controller's logs", not bad, "; ".join(bad[:3]))
    except (RuntimeError, TimeoutError, OSError, KeyError, StopIteration) as exc:
        check("the test ran to its end", False, f"{type(exc).__name__}: {exc}")
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
        for proc in procs:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        if th is not None:
            th.down()
        node.close()
    failed = [c for c in checks if not c["ok"]]
    log(f"\n{len(checks) - len(failed)} of {len(checks)} checks passed" + (f" - logs in {work}" if failed or args.work else ""))
    if args.report:
        Path(args.report).write_text(json.dumps({"passed": not failed, "checks": checks}, indent=2) + "\n")
    if not args.work and not failed:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
