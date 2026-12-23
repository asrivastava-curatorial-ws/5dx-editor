#!/usr/bin/env python3
"""End-to-end test of an Arduino in place of the ESP32 - with the Arduino firmware's own code on this PC.

    python integration/run_arduino_integration.py

What runs:

    arduino_sim                   firmware/esp32-actuator-bridge/src/main_arduino.cpp, compiled for this PC with
                                  working stand-ins for the Arduino API and the Servo library. Its USB port is a
                                  pseudo-terminal; its servos are the pulses it prints. It copies what the boards
                                  do when a program opens their port: a Mega 2560 restarts and never starts its
                                  firmware if a byte arrives in the first second; at the wrong speed a board
                                  hears nonsense; a Leonardo does not restart.
    5dx controller ...            check-platform, nudge, pose - the commissioning commands of docs/FIRST_TEST.md
    5dx theatre up                the Control Server and this computer's motion controller (two processes), the
                                  platform's board given with `5dx theatre platform --usb PORT --board arduino`

Checked: the address `serial://PORT?board=arduino` reaches the firmware (250000 baud, 2 s of silence after
the port is opened) and the commissioning commands turn the servo they name by the pulse that belongs to
the angle; without `board=arduino` there is no answer; a programme made for the servo platform is added,
PLAY moves all six servos inside their pulse range with nothing lost or refused on the link, STOP and
`5dx theatre down` bring them back to the middle; a Leonardo is reached without the silence; no
errors in the logs.

With --pca9685 the firmware is built for a PCA9685 servo shield (FIVEDX_PCA9685, environment
uno-pca9685-servo): the servos are then the pulses of a modelled chip on its I2C bus, a few microseconds off
the wanted ones (it makes them in steps of 4.9 us), and a board without its shield must report a fault.
Needs Linux, g++ and this package with the "studio" extra (for the test video). No hardware: what a real
ATmega does with its timers and its USB chip is not part of this test.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_effects_integration import ROOT, free_port, log, make_video, wait_for
from run_theatre_integration import test_pattern

from fivedx_motion import motionfile
from fivedx_motion.platform_config import load_platform_config
from fivedx_studio.theatre import Theatre

EXAMPLE = ROOT / "config" / "platforms" / "example-rotary-6dof.toml"
FIRMWARE = ROOT / "firmware" / "esp32-actuator-bridge"


def build_sim(out: Path, pca9685: bool = False) -> Path:
    """test/host/arduino_sim as its Makefile builds it, into ``out`` (the source tree stays as it is)."""
    host, lib = FIRMWARE / "test" / "host", FIRMWARE / "lib" / "fivedx_link" / "src"
    include = [f"-I{host / 'arduino_host'}", f"-I{lib}", f"-I{FIRMWARE / 'include'}", "-DARDUINO=10819"]
    if pca9685:
        include.append("-DFIVEDX_PCA9685=1")
    strict = ["-O2", "-Wall", "-Wextra", "-Werror", "-pedantic"]
    out.mkdir(parents=True, exist_ok=True)
    for cmd in (["g++", "-std=gnu++11", *strict, *include, "-DFIVEDX_ESTOP_PIN=8", "-c", "-o", str(out / "arduino_main.o"),
                 str(FIRMWARE / "src" / "main_arduino.cpp")],
                ["g++", "-std=c++17", *strict, "-DFIVEDX_CRC_SMALL=1", *include, "-o", str(out / "arduino_sim"),
                 str(host / "arduino_sim.cpp"), str(host / "arduino_sim_speed.cpp"), str(out / "arduino_main.o"),
                 str(lib / "fivedx_link.cpp")]):
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"the Arduino firmware does not build for this PC:\n{res.stderr[-2000:]}")
    return out / "arduino_sim"


class Board:
    """One arduino_sim process: its port, what it said and where its servos are."""

    def __init__(self, binary: Path, work: Path, name: str, boot: str, *extra: str) -> None:
        self.device = str(work / name)
        self.log = (work / "logs" / f"{name}.log").open("w")
        self.proc = subprocess.Popen([str(binary), "--boot", boot, "--link", self.device, *extra], stdout=subprocess.PIPE,
                                     text=True)
        assert self.proc.stdout is not None
        first = self.proc.stdout.readline()
        self.log.write(first)
        if not first.startswith("arduino_sim: port "):
            raise RuntimeError(f"{name} did not start: {first!r}")
        self.events: list[tuple[int, str]] = []
        self.pulses: list[list[int]] = []
        self.lock = threading.Lock()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.log.write(line)
            kind, at, *rest = line.split()
            with self.lock:
                if kind == "event":
                    self.events.append((int(at), " ".join(rest)))
                elif kind == "pulse":
                    self.pulses.append([int(x) for x in rest])

    def said(self, what: str) -> list[int]:
        with self.lock:
            return [at for at, text in self.events if text == what]

    def now(self) -> list[int]:
        with self.lock:
            return list(self.pulses[-1]) if self.pulses else []

    def take(self) -> list[list[int]]:
        """The pulses since the last call (the last one stays, as the start of the next stretch)."""
        with self.lock:
            pulses, self.pulses = self.pulses, self.pulses[-1:]
        return pulses

    def swing(self) -> list[int]:
        return [max(col) - min(col) for col in zip(*self.take(), strict=True)]

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.log.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--5dx", dest="fivedx", default=str(Path(sys.executable).with_name("5dx")), help="this product's command")
    ap.add_argument("--work", help="working directory (default: a temporary one, removed afterwards)")
    ap.add_argument("--report", help="write the result as JSON")
    ap.add_argument("--pca9685", action="store_true", help="the firmware for a PCA9685 servo shield (FIVEDX_PCA9685)")
    args = ap.parse_args()
    tol = 3 if args.pca9685 else 0         # how far a pulse may be from the wanted one (the shield's steps)
    swing_tol = 2 + 2 * tol

    def middle(pulses: list[int]) -> bool:
        return len(pulses) == 6 and all(abs(p - 1500) <= tol for p in pulses)

    if not sys.platform.startswith("linux") or shutil.which("g++") is None:
        log("this test needs Linux and g++ (the Arduino firmware is built as a program for this PC)")
        return 2
    work = Path(args.work).resolve() if args.work else Path(tempfile.mkdtemp(prefix="5dx-arduino-it-"))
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

    def profile_for(board: Board, options: str, name: str) -> Path:
        path = work / f"{name}.toml"
        path.write_text(re.sub(r'^address = "[^"]*"', f'address = "serial://{board.device}?{options}"', EXAMPLE.read_text(),
                               count=1, flags=re.M))
        return path

    boards: list[Board] = []
    th: Theatre | None = None
    try:
        log("1/6 the Arduino firmware, built for this PC")
        sim = build_sim(work / "build", args.pca9685)
        mega = Board(sim, work, "mega", "mega")
        boards.append(mega)
        wait_for(lambda: middle(mega.now()), 5, "the firmware starts")
        check("the firmware builds from src/main_arduino.cpp and puts every servo in the middle of its travel",
              middle(mega.now()) and mega.said("started") != [], f"{mega.now()} us")
        said = tool("controller", "ports")
        check("`5dx controller ports` lists this computer's USB ports", bool(said.strip()), said.strip().splitlines()[0])

        log("2/6 commissioning on a Mega 2560: each program's opening of the port restarts the board")
        own = profile_for(mega, "board=arduino", "my-platform")
        said = tool("controller", "check-platform", str(own))
        check("check-platform accepts the profile with board=arduino", "configuration OK" in said and "6 servo arms" in said)
        started = time.monotonic()
        said = tool("controller", "nudge", "--platform", str(own), "--actuator", "1", "--by", "15", "--hold", "0.3")
        with_silence = time.monotonic() - started
        swing = mega.swing()
        check("`nudge` turns servo 1 by 15 degrees (167 us of the 2000 us for 180 degrees), no other servo, and back",
              "servo 1: horn up 15.0 deg" in said and "back where it was" in said and abs(swing[0] - 167) <= swing_tol
              and max(swing[1:]) == 0 and middle(mega.now()), f"pulses moved by {swing}")
        quiet = mega.said("first-byte")[0] - mega.said("reset")[0]
        check("the board was restarted by the open port and left alone for 2 s: its boot loader started the firmware",
              len(mega.said("reset")) == 1 and mega.said("hung") == [] and quiet >= 1950, f"first byte after {quiet} ms")
        said = tool("controller", "nudge", "--platform", str(own), "--actuator", "4", "--by", "-10", "--hold", "0.3")
        swing = mega.swing()
        check("the next program finds the board again: servo 4 goes 10 degrees down (111 us) and back",
              "servo 4: horn down 10.0 deg" in said and abs(swing[3] - 111) <= swing_tol and sum(swing) == swing[3], f"pulses moved by {swing}")
        said = tool("controller", "pose", "--platform", str(own), "--pose", "0,0,0.005,0,0,0", "--hold", "0.5")
        swing = mega.swing()
        check("`pose` lifts the platform 5 mm: every horn about 12 degrees up, and back",
              said.count("reached") == 2 and all(125 <= s <= 145 for s in swing) and middle(mega.now()), f"pulses moved by {swing}")

        log("3/6 what the board option is for")
        wrong = profile_for(mega, "baud=921600", "as-an-esp32")
        said = tool("controller", "nudge", "--platform", str(wrong), "--actuator", "1", "--by", "15", "--hold", "0.3", ok=(2,))
        check("without board=arduino (an ESP32's speed, and no silence) the board does not answer, and nothing moves",
              "no reply from the actuator controller" in said and max(mega.swing()) == 0 and len(mega.said("hung")) == 1,
              "the Mega's boot loader heard the first command")
        leonardo = Board(sim, work, "leonardo", "none")
        boards.append(leonardo)
        wait_for(lambda: middle(leonardo.now()), 5, "the second board starts")
        fast = profile_for(leonardo, "board=arduino&settle=0", "leonardo-platform")
        started = time.monotonic()
        said = tool("controller", "nudge", "--platform", str(fast), "--actuator", "2", "--by", "15", "--hold", "0.3")
        took = time.monotonic() - started
        swing = leonardo.swing()
        check("a Leonardo (USB in its chip) is not restarted: settle=0 reaches it at once",
              "servo 2: horn up 15.0 deg" in said and abs(swing[1] - 167) <= swing_tol and leonardo.said("reset") == []
              and took < with_silence - 1.0,
              f"{took:.1f} s for the whole nudge; {with_silence:.1f} s on the Mega with its 2 s of silence")
        leonardo.close()
        if args.pca9685:
            bare = Board(sim, work, "no-shield", "none", "--no-shield")
            boards.append(bare)
            said = tool("controller", "nudge", "--platform", str(profile_for(bare, "board=arduino&settle=0", "no-shield")),
                        "--actuator", "1", "--by", "15", "--hold", "0.3", ok=(0, 1, 2))
            check("a board whose servo shield does not answer reports a fault, and nothing moves",
                  "fault" in said.lower() and max(bare.now() or [0]) == 0, said.strip().splitlines()[-1] if said.strip() else "")
            bare.close()

        log("4/6 a programme for the servo platform, and the theatre with the board on a USB port")
        video, motion = work / "ride.mp4", work / "ride.motion"
        make_video(video, 20.0)
        tool("extract", "generate", str(video), "-o", str(motion), "--projection", "360", "--programme-id", "1",
             "--profile", str(own), "-q")
        mf = motionfile.read_motion(motion)             # the test video asks for little motion: a pattern on all six axes
        limits = load_platform_config(own).limits
        motionfile.write_motion(motion, mf.header, test_pattern(float(mf.header["duration_s"]), float(mf.header["sample_rate_hz"]),
                                                                limits.position_max))
        port = free_port()
        theatre("init", "--port", str(port), "--players", "1")
        theatre("platform", "--id", "PLATFORM-01", "--profile", str(EXAMPLE), "--usb", mega.device, "--board", "arduino")
        check("`5dx theatre platform --usb PORT --board arduino` writes the board's address",
              f'address = "serial://{mega.device}?board=arduino"' in (folder / "theatre.toml").read_text())
        resets = len(mega.said("reset"))
        said = theatre("up")
        th = Theatre(folder)
        client = th.client()

        def platform() -> dict[str, Any]:
            return next(d for d in client.devices()["motion_platforms"] if d["device_id"] == "PLATFORM-01")

        wait_for(lambda: platform()["connection"] == "CONNECTED" and platform()["state"] == "READY", 40, "the platform is ready")
        first = platform()
        check("the theatre starts, restarts the board once, waits for it, and the platform is ready",
              client.up() and not first["errors"] and len(mega.said("reset")) == resets + 1 and len(mega.said("hung")) == 1,
              f"state {first['state']}")

        log("5/6 the show")
        said = theatre("add", str(video), str(motion), "--title", "Test ride")
        check("the video is added under its code", 'video 1 "Test ride" is ready' in said)
        mega.take()
        said = theatre("play", "1")
        check("`5dx theatre play 1` is accepted", "PLAY: accepted" in said, said.strip())
        wait_for(lambda: client.state()["timeline"]["state"] == "PLAYING" and (client.state()["position_s"] or 0) > 9.0, 60,
                 "the video plays")
        plat = platform()
        counters = (plat["details"].get("link") or {})
        counters = counters.get("counters") or counters
        pulses = mega.take()
        swing = [max(col) - min(col) for col in zip(*pulses, strict=True)]
        low, high = min(min(p) for p in pulses), max(max(p) for p in pulses)
        check("PLAY moves all six servos, inside the pulses of their travel",
              plat["state"] == "RUNNING" and plat["programme_id"] == 1 and min(swing) > 150 and 500 <= low and high <= 2500
              and not plat["errors"],
              f"state {plat['state']}; each servo's pulse moved by {min(swing)} to {max(swing)} us, between {low} and {high} us")
        check("nothing was lost, refused or late on the USB link",
              counters.get("status_received", 0) > 500 and all(counters.get(k, 1) == 0 for k in
                                                               ("device_lost", "device_invalid", "device_stale", "device_timeouts",
                                                                "status_invalid", "link_faults")),
              ", ".join(f"{k} {counters.get(k, '?')}" for k in ("status_received", "device_lost", "device_invalid", "device_stale")))
        theatre("stop")
        wait_for(lambda: client.state()["timeline"]["state"] == "STOPPED", 20, "stop")
        wait_for(lambda: middle(mega.now()), 20, "the servos come back")
        check("STOP brings every servo back to the middle", middle(mega.now()), platform()["state"])

        log("6/6 switching off")
        said = theatre("down")
        check("`5dx theatre down` stops both processes", "controller, server" in said and not client.up(), said.strip())
        time.sleep(1.0)
        check("the board stays in the middle when nobody speaks to it, and was never stuck in its boot loader again",
              middle(mega.now()) and len(mega.said("hung")) == 1 and mega.said("wrong-speed 921600") == [])
        bad = []
        for name in ("server", "controller"):
            text = (folder / "logs" / f"{name}.log").read_text(errors="replace")
            bad += [f"{name}: {line[:140]}" for line in text.splitlines() if re.search(r"\b(ERROR|CRITICAL|Traceback)\b", line)]
        check("no errors in the server's and the controller's logs", not bad, "; ".join(bad[:3]))
    except (RuntimeError, TimeoutError, OSError, KeyError, StopIteration, IndexError) as exc:
        check("the test ran to its end", False, f"{type(exc).__name__}: {exc}")
    finally:
        if th is not None:
            th.down()
        for board in boards:
            board.close()
    failed = [c for c in checks if not c["ok"]]
    log(f"\n{len(checks) - len(failed)} of {len(checks)} checks passed" + (f" - logs in {work}" if failed or args.work else ""))
    if args.report:
        Path(args.report).write_text(json.dumps({"passed": not failed, "checks": checks}, indent=2) + "\n")
    if not args.work and not failed:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
