"""The theatre on this computer: the Control Server and this computer's motion controller as two
background processes in one folder - what the Editor's Control Server window and ``5dx theatre`` use.

    <folder>/theatre.toml        what you set: the port, the motion platforms this computer drives
    <folder>/server.toml         written from it for the Control Server      (5dx server -c ... serve)
    <folder>/controller.toml     ... and for the motion controller           (5dx controller run -c ...)
    <folder>/server-data/        the Control Server's database, its secret and the videos
    <folder>/controller-cache/   the motion files the controller has fetched
    <folder>/players/            a config.json for each VR player
    <folder>/logs/  <folder>/run/    log files; the numbers of the running processes

The processes are started detached: they keep running when the Editor is closed, and are found
again through ``run/``. Nothing here needs the desktop toolkit.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import PRODUCT_TITLE, child_flags, self_command

DEFAULT_PORT = 8080
ENV_FOLDER = "FIVEDX_THEATRE"
PLAYBACK = ("play", "pause", "resume", "stop", "restart", "sync", "black_screen")
PROJECTIONS = ("360", "180", "flat")
STEREO = ("mono", "sbs", "ou")


class TheatreError(RuntimeError):
    pass


def default_folder() -> Path:
    env = os.environ.get(ENV_FOLDER)
    return Path(env).expanduser() if env else Path.home() / "5Dx" / "theatre"


def lan_address() -> str:
    """This computer's address on its network, as the headsets reach it (127.0.0.1 if it has none)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.168.10.1", 9))          # nothing is sent: it only asks which interface would be used
        return str(probe.getsockname()[0])
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return bool(ok) and code.value == 259                    # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _toml(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    return json.dumps(str(value), ensure_ascii=False)


def motion_summary(path: str | Path) -> dict[str, Any]:
    """What a .motion file says about itself: its code (programme id), length, and its video's layout if recorded."""
    from fivedx_motion import motionfile

    try:
        header = motionfile.read_header(path)
    except (OSError, ValueError) as exc:
        raise TheatreError(f"{Path(path).name}: {exc}") from exc
    settings = (header.get("generation") or {}).get("settings") or {}
    video = header.get("video") or {}
    projection = str(settings.get("projection", video.get("projection", "")))
    stereo = str(settings.get("stereo", video.get("stereo", "")))
    return {
        "code": int(header["programme_id"]),
        "duration_s": float(header["duration_s"]),
        "projection": projection if projection in PROJECTIONS else "",
        "stereo": stereo if stereo in STEREO else "",
        "video_sha256": str(video.get("sha256", "")),
        "video_filename": str(video.get("filename", "")),
        "effects": bool(header.get("effects")),
    }


# ------------------------------------------------------------------------------------------ settings

@dataclass
class Platform:
    """A motion platform this computer drives."""

    id: str
    profile: str                 # its profile (.toml)
    address: str = ""            # its board, if not the profile's: serial:///dev/ttyACM0?board=arduino, udp://ADDRESS:47000
    driver: str = ""             # "simulation": no board at all (trying things out)


@dataclass
class Settings:
    port: int = DEFAULT_PORT
    admin_password: str = ""
    players: int = 2             # VR-01 .. VR-NN are shown on the server's page and get setup files
    platforms: list[Platform] = field(default_factory=list)


# ------------------------------------------------------------------------------------------ the server's API

class Client:
    """The Control Server's HTTP API, as the admin of this theatre."""

    def __init__(self, base: str, password: str, username: str = "admin") -> None:
        self.base = base.rstrip("/")
        self.username = username
        self.password = password
        self.token = ""

    def call(self, method: str, path: str, body: Any = None, upload: Path | None = None, timeout: float = 10.0) -> Any:
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        data: Any = None
        if upload is not None:
            data = upload.open("rb")
            headers.update({"Content-Type": "application/octet-stream", "Content-Length": str(upload.stat().st_size)})
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                text = reply.read().decode()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            if exc.code == 401 and path != "/api/v1/auth/login":
                self.token = ""
            raise TheatreError(_explain(exc.code, detail)) from exc
        except (OSError, ValueError) as exc:
            raise TheatreError(f"the Control Server does not answer at {self.base} ({exc})") from exc
        finally:
            if upload is not None and data is not None:
                data.close()
        return json.loads(text) if text else None

    def up(self, timeout: float = 2.0) -> bool:
        try:
            return bool(self.call("GET", "/api/v1/health", timeout=timeout))
        except TheatreError:
            return False

    def login(self) -> None:
        if self.token:
            return
        if not self.password:
            raise TheatreError("no password for the Control Server's admin account")
        reply = self.call("POST", "/api/v1/auth/login", {"username": self.username, "password": self.password})
        self.token = str(reply["token"])

    def get(self, path: str, timeout: float = 5.0) -> Any:
        self.login()
        return self.call("GET", path, timeout=timeout)

    def programmes(self) -> list[dict[str, Any]]:
        return list(self.get("/api/v1/programmes"))

    def devices(self) -> dict[str, list[dict[str, Any]]]:
        return dict(self.get("/api/v1/devices"))

    def state(self) -> dict[str, Any]:
        return dict(self.get("/api/v1/playback/state"))

    def command(self, action: str, code: int | None = None, enabled: bool | None = None) -> dict[str, Any]:
        """PLAY (a code), PAUSE, RESUME, STOP, RESTART, SYNC, BLACK_SCREEN (on or off)."""
        self.login()
        body = {k: v for k, v in (("programme_id", code), ("enabled", enabled)) if v is not None}
        return dict(self.call("POST", f"/api/v1/playback/{action.lower().replace('_', '-')}", body or None, timeout=180.0))

    def remove(self, code: int) -> None:
        self.login()
        self.call("DELETE", f"/api/v1/programmes/{int(code)}")

    def add_video(self, video: Path, motion: Path, title: str = "", projection: str = "", stereo: str = "",
                  loop: bool = True, progress: Any = None) -> dict[str, Any]:
        """A video and its .motion file under the code the .motion file carries: upload, check, publish.

        A video already there under that code is replaced (not while it is playing)."""
        say = progress or (lambda _text: None)
        video, motion = Path(video), Path(motion)
        if not video.is_file() or not motion.is_file():
            raise TheatreError("choose the video and its .motion file")
        info = motion_summary(motion)
        code = info["code"]
        fields = {"name": title or video.stem, "projection": projection or info["projection"] or "360",
                  "stereo": stereo or info["stereo"] or "mono", "loop": bool(loop)}
        self.login()
        existing = {int(p["programme_id"]) for p in self.programmes()}
        if code in existing:
            self.call("POST", f"/api/v1/programmes/{code}/unpublish")
            self.call("PATCH", f"/api/v1/programmes/{code}", fields)
        else:
            self.call("POST", "/api/v1/programmes", {"programme_id": code, **fields})
        say(f"video {code}: sending {video.name} ({video.stat().st_size / 1e6:.0f} MB)")
        name = urllib.parse.quote(video.name)
        self.call("PUT", f"/api/v1/programmes/{code}/video?filename={name}", upload=video, timeout=3600.0)
        say(f"video {code}: sending {motion.name}")
        self.call("PUT", f"/api/v1/programmes/{code}/motion?filename={urllib.parse.quote(motion.name)}", upload=motion,
                  timeout=600.0)
        say(f"video {code}: checking")
        return dict(self.call("POST", f"/api/v1/programmes/{code}/publish", timeout=600.0))


def _explain(status: int, text: str) -> str:
    """The server's refusal as a sentence (a failed check of a video names what failed)."""
    try:
        detail = json.loads(text).get("detail")
    except (ValueError, AttributeError):
        return f"{status}: {text[:300]}"
    if isinstance(detail, dict):
        checks = [f"{c['check']}: {c['detail']}" for c in detail.get("checks", []) if c.get("status") == "fail"]
        message = str(detail.get("message") or detail.get("detail") or detail.get("result") or "refused")
        return message + (" - " + "; ".join(checks) if checks else "")
    return str(detail) if detail else f"{status}: {text[:300]}"


# ------------------------------------------------------------------------------------------ the folder

class Theatre:
    def __init__(self, folder: str | Path | None = None, load: bool = True) -> None:
        """``load=False``: do not read the folder's theatre.toml (one that cannot be read is put aside when saving)."""
        self.folder = Path(folder).expanduser().resolve() if folder else default_folder().resolve()
        self.settings = Settings()
        self._processes: dict[str, subprocess.Popen[bytes]] = {}
        self._unread = not load and self.file.is_file()
        if load and self.file.is_file():
            self.load()

    # ------------------------------------------------------------------ files
    @property
    def file(self) -> Path:
        return self.folder / "theatre.toml"

    @property
    def data_dir(self) -> Path:
        return self.folder / "server-data"

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.settings.port}"

    def device_url(self, address: str = "127.0.0.1") -> str:
        return f"ws://{address}:{self.settings.port}/ws/v1/device"

    def load(self) -> None:
        try:
            data = tomllib.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise TheatreError(f"{self.file}: {exc}") from exc
        server = data.get("server", {})
        try:
            self.settings = Settings(
                port=int(server.get("port", DEFAULT_PORT)),
                admin_password=str(server.get("admin_password", "")),
                players=int(server.get("players", 2)),
                platforms=[Platform(id=str(p["id"]), profile=str(p["profile"]), address=str(p.get("address", "")),
                                    driver=str(p.get("driver", ""))) for p in data.get("platforms", [])],
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise TheatreError(f"{self.file}: missing or wrong value {exc}") from exc
        self.check()

    def check(self) -> None:
        s = self.settings
        if not 1 <= s.port <= 65535:
            raise TheatreError("the port must be 1 to 65535")
        if not 1 <= s.players <= 99:
            raise TheatreError("1 to 99 players")
        ids = [p.id for p in s.platforms]
        if len(set(ids)) != len(ids):
            raise TheatreError("two platforms have the same name")
        for p in s.platforms:
            if not p.id or not p.id.replace("-", "").replace("_", "").replace(".", "").isalnum():
                raise TheatreError(f"platform name '{p.id}': letters, digits, - _ . only")
            if p.driver not in ("", "simulation"):
                raise TheatreError(f"{p.id}: driver can only be \"simulation\" here (the profile says how the board is reached)")

    def save(self) -> None:
        self.check()
        s = self.settings
        if not s.admin_password:
            s.admin_password = secrets.token_urlsafe(9)
        self.folder.mkdir(parents=True, exist_ok=True)
        if self._unread:                      # a file that could not be read is kept, beside the new one
            self.file.replace(self.file.with_name("theatre.toml.unreadable"))
            self._unread = False
        lines = [
            f"# The theatre on this computer - {PRODUCT_TITLE} (the Control Server window, or `5dx theatre ...`).",
            "# server.toml and controller.toml are written from this file each time the theatre is started.", "",
            "[server]",
            f"port = {s.port}                 # the headsets, the motion controller and the web page connect here",
            f"admin_password = {_toml(s.admin_password)}   # of the account \"admin\" (its first password: changed on the web page, change it here too)",
            f"players = {s.players}                 # VR-01 .. are shown and get setup files",
        ]
        for p in s.platforms:
            lines += ["", "[[platforms]]             # a motion platform this computer drives", f"id = {_toml(p.id)}",
                      f"profile = {_toml(p.profile)}"]
            if p.address:
                lines.append(f"address = {_toml(p.address)}")
            if p.driver:
                lines.append(f"driver = {_toml(p.driver)}")
        self.file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if sys.platform != "win32":
            self.file.chmod(0o600)

    def device_key(self, device_id: str) -> str:
        from fivedx_server.security import SecretStore

        self.data_dir.mkdir(parents=True, exist_ok=True)
        return str(SecretStore(self.data_dir).device_key(device_id))

    def write_configs(self) -> None:
        """server.toml and controller.toml from the settings."""
        self.save()
        s = self.settings
        for sub in ("logs", "run", "server-data", "controller-cache"):
            (self.folder / sub).mkdir(parents=True, exist_ok=True)
        head = "# Written from theatre.toml when the theatre is started - change that file, not this one.\n\n"
        (self.folder / "server.toml").write_text(head + "\n".join([
            "[server]", 'host = "0.0.0.0"', f"port = {s.port}", f"data_dir = {_toml(self.data_dir)}", 'log_format = "text"', "",
            "[security]", f"initial_admin_password = {_toml(s.admin_password)}", "",
            "[devices]", f"expected_vr_players = {s.players}", f"expected_platforms = {max(1, len(s.platforms))}", "",
        ]), encoding="utf-8")
        lines = ["[controller]", f"server_url = {_toml(self.device_url())}", 'cache_dir = "controller-cache"', 'log_format = "text"']
        for p in s.platforms:
            profile = Path(p.profile).expanduser()
            lines += ["", "[[platforms]]", f"config = {_toml(profile if profile.is_absolute() else (self.folder / profile))}",
                      f"id = {_toml(p.id)}", f"device_key = {_toml(self.device_key(p.id))}"]
            if p.address:
                lines.append(f"address = {_toml(p.address)}")
            if p.driver:
                lines.append(f"driver = {_toml(p.driver)}")
        controller = self.folder / "controller.toml"
        controller.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
        if sys.platform != "win32":
            for path in (self.folder / "server.toml", controller):
                path.chmod(0o600)

    def player_files(self, address: str = "", count: int | None = None) -> list[Path]:
        """A config.json for VR-01 .. (5Dx Player): its name, the server's address, its key."""
        address = address or lan_address()
        out = []
        folder = self.folder / "players"
        folder.mkdir(parents=True, exist_ok=True)
        for n in range(1, (count or self.settings.players) + 1):
            name = f"VR-{n:02d}"
            path = folder / f"{name}.json"
            path.write_text(json.dumps({"client_id": name, "server_url": self.device_url(address),
                                        "device_key": self.device_key(name)}, indent=2) + "\n", encoding="utf-8")
            out.append(path)
        return out

    def check_platforms(self) -> list[str]:
        """What is wrong with the platforms' profiles ([] = nothing)."""
        from fivedx_motion.platform_config import PlatformConfigError, load_platform_config

        problems = []
        for p in self.settings.platforms:
            profile = Path(p.profile).expanduser()
            try:
                cfg = load_platform_config(profile if profile.is_absolute() else self.folder / profile)
            except (OSError, PlatformConfigError) as exc:
                problems.append(f"{p.id}: {exc}")
                continue
            if not p.driver and not (p.address or cfg.address) and cfg.driver != "simulation":
                problems.append(f"{p.id}: no address of its board (in the profile, or here)")
            if not p.driver and p.address and cfg.driver in ("esp32", "servo_electric"):
                from fivedx_motion.transport import TransportError, transport_from_address

                try:
                    transport_from_address(p.address)       # nothing is opened: the address is only read
                except TransportError as exc:
                    problems.append(f"{p.id}: {exc}")
        return problems

    # ------------------------------------------------------------------ the two processes
    def client(self) -> Client:
        return Client(self.base_url, self.settings.admin_password)

    def _pid_file(self, name: str) -> Path:
        return self.folder / "run" / f"{name}.pid"

    def pid(self, name: str) -> int | None:
        """The running process "server" or "controller" (None: not running)."""
        process = self._processes.get(name)
        if process is not None:
            if process.poll() is None:
                return process.pid
            del self._processes[name]
        try:
            pid = int(self._pid_file(name).read_text().strip())
        except (OSError, ValueError):
            return None
        if process is not None and process.pid == pid:           # ours, and it has ended
            self._pid_file(name).unlink(missing_ok=True)
            return None
        return pid if pid_alive(pid) else None

    def _spawn(self, name: str, args: list[str]) -> None:
        log = (self.folder / "logs" / f"{name}.log").open("ab")
        kw: dict[str, Any] = {"stdout": log, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL, "cwd": str(self.folder)}
        if sys.platform == "win32":
            kw["creationflags"] = child_flags() | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kw["start_new_session"] = True            # it outlives the Editor
            # From an AppImage the program's files are a mount, and it lasts while some process holds the end
            # of a pipe that the AppImage's runtime handed to the first one. Python closes inherited file
            # descriptors in a child unless told not to: these two must keep that one, or their files are
            # gone the moment the Editor (or `5dx theatre up`) ends.
            kw["close_fds"] = not os.environ.get("APPDIR")
        try:
            process = subprocess.Popen([*self_command(), *args], **kw)
        finally:
            log.close()
        self._processes[name] = process
        self._pid_file(name).write_text(f"{process.pid}\n")

    def _end(self, name: str, wait: float = 8.0) -> bool:
        pid = self.pid(name)
        if pid is None:
            self._pid_file(name).unlink(missing_ok=True)
            return False
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
        deadline = time.monotonic() + wait
        while self.pid(name) is not None and time.monotonic() < deadline:
            time.sleep(0.1)
        if self.pid(name) is not None and sys.platform != "win32":
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
            time.sleep(0.2)
        self._pid_file(name).unlink(missing_ok=True)
        return True

    def start_server(self, wait: float = 30.0) -> None:
        if self.pid("server") is not None and self.client().up():
            return
        if self.client().up():
            raise TheatreError(f"something else already answers on port {self.settings.port}: choose another port, or stop it")
        self.write_configs()
        self._spawn("server", ["server", "-c", str(self.folder / "server.toml"), "serve"])
        deadline = time.monotonic() + wait
        client = self.client()
        while time.monotonic() < deadline:
            if client.up(timeout=1.0):
                return
            if self.pid("server") is None:
                break
            time.sleep(0.2)
        raise TheatreError("the Control Server did not start:\n" + self.log_tail("server", 12))

    def start_controller(self) -> None:
        """This computer's motion controller, for the platforms of the settings (needs the server)."""
        if not self.settings.platforms:
            raise TheatreError("no motion platform is set up on this computer")
        problems = self.check_platforms()
        if problems:
            raise TheatreError("; ".join(problems))
        self._end("controller")
        self.write_configs()
        self._spawn("controller", ["controller", "run", "-c", str(self.folder / "controller.toml")])
        time.sleep(0.6)
        if self.pid("controller") is None:
            raise TheatreError("the motion controller did not start:\n" + self.log_tail("controller", 12))

    def up(self, controller: bool = True) -> None:
        self.start_server()
        if controller and self.settings.platforms:
            self.start_controller()

    def down(self) -> list[str]:
        """Stop both; returns what was running."""
        return [name for name in ("controller", "server") if self._end(name)]

    def status(self) -> dict[str, Any]:
        client = self.client()
        return {"folder": str(self.folder), "port": self.settings.port, "server": client.up(), "server_pid": self.pid("server"),
                "controller_pid": self.pid("controller"), "platforms": [p.id for p in self.settings.platforms]}

    def log_tail(self, name: str, lines: int = 30) -> str:
        try:
            text = (self.folder / "logs" / f"{name}.log").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        return "\n".join(text.splitlines()[-lines:])


# ------------------------------------------------------------------------------------------ 5dx theatre

def _time(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    seconds = max(0.0, float(seconds))
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def print_status(th: Theatre) -> int:
    st = th.status()
    print(f"folder      {st['folder']}")
    print(f"server      {'running' if st['server'] else 'not running'}, port {st['port']}"
          + (f", http://{lan_address()}:{st['port']}/" if st["server"] else ""))
    names = ", ".join(st["platforms"]) or "no platform set up"
    print(f"controller  {'running' if st['controller_pid'] else 'not running'} ({names})")
    if not st["server"]:
        return 1
    client = th.client()
    state = client.state()
    tl = state["timeline"]
    print(f"show        {tl['state']}" + (f" video {tl['programme_id']} {state.get('programme_name') or ''} at "
                                         f"{_time(state.get('position_s'))}" if tl.get("programme_id") else "")
          + ("  [black screens]" if state.get("black_screen") else ""))
    for p in client.programmes():
        ready = "ready" if p["published"] else f"not ready ({p['validation']['status']})"
        print(f"  video {p['programme_id']:<4} {p['name'][:32]:32s} {_time(p.get('duration_s'))}  {p['projection']} {p['stereo']}  {ready}")
    devices = client.devices()
    for d in devices["motion_platforms"] + devices["vr_players"]:
        if d["connection"] == "OFFLINE" and not d.get("registered"):
            continue
        drift = "" if d.get("drift_ms") is None else f"  drift {d['drift_ms']:+.0f} ms"
        print(f"  {d['device_id']:12s} {d['connection']:9s} {d['state']}{drift}" + ("  " + "; ".join(d["errors"][-2:]) if d.get("errors") else ""))
    return 0


def main(argv: list[str] | None = None, prog: str = "5dx theatre") -> int:
    p = argparse.ArgumentParser(prog=prog, description="The theatre on this computer: the Control Server and this computer's "
                                "motion controller, videos by code, playback.")
    p.add_argument("-d", "--folder", help=f"the theatre's folder (default: ${ENV_FOLDER}, or ~/5Dx/theatre)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", help="make the folder and its theatre.toml")
    s.add_argument("--port", type=int)
    s.add_argument("--players", type=int)
    s = sub.add_parser("platform", help="add (or change, or --remove) a motion platform this computer drives")
    s.add_argument("--id", default="PLATFORM-01")
    s.add_argument("--profile", help="the platform's profile (.toml)")
    s.add_argument("--usb", default="", metavar="PORT", help="its board is on this USB port (/dev/ttyACM0, COM3; "
                   "`5dx controller ports` lists them), if the profile does not say")
    s.add_argument("--board", choices=("esp32", "arduino"), default="esp32", help="with --usb: the board on that port (default: esp32)")
    s.add_argument("--address", default="", help="its board, if not the profile's and not on USB: udp://ADDRESS:47000")
    s.add_argument("--simulate", action="store_true", help="no board: simulated actuators (trying things out)")
    s.add_argument("--remove", action="store_true")
    s = sub.add_parser("up", help="start the Control Server and the motion controller (they keep running)")
    s.add_argument("--no-controller", action="store_true")
    sub.add_parser("down", help="stop both")
    sub.add_parser("status", help="what is running, the videos, the devices")
    s = sub.add_parser("add", help="add a video with its .motion file, under the code the .motion file carries")
    s.add_argument("video")
    s.add_argument("motion")
    s.add_argument("--title", default="")
    s.add_argument("--projection", choices=PROJECTIONS, default="")
    s.add_argument("--stereo", choices=STEREO, default="")
    s.add_argument("--no-loop", action="store_true", help="play once (default: again and again)")
    s = sub.add_parser("remove", help="remove a video")
    s.add_argument("code", type=int)
    s = sub.add_parser("play", help="play a video by its code, on every headset and platform")
    s.add_argument("code", type=int)
    for name, text in (("pause", "hold the show"), ("resume", "go on"), ("stop", "stop the show (platforms go to neutral)"),
                       ("sync", "bring every device back to the clock")):
        sub.add_parser(name, help=text)
    s = sub.add_parser("black", help="black screens on or off")
    s.add_argument("state", choices=("on", "off"))
    s = sub.add_parser("players", help="write a config.json for each VR player (VR-01 ..)")
    s.add_argument("--address", default="", help="this computer's address on the headsets' network (default: found)")
    s.add_argument("--count", type=int)
    s = sub.add_parser("log", help="the last lines of a log")
    s.add_argument("which", choices=("server", "controller"))
    args = p.parse_args(argv)
    try:
        th = Theatre(args.folder)
        if args.cmd == "init":
            if args.port:
                th.settings.port = args.port
            if args.players:
                th.settings.players = args.players
            th.save()
            print(f"{th.file}")
            return 0
        if args.cmd == "platform":
            others = [x for x in th.settings.platforms if x.id != args.id]
            if args.remove:
                th.settings.platforms = others
            else:
                if not args.profile:
                    print("--profile is needed", file=sys.stderr)
                    return 1
                address = args.address
                if args.usb:
                    if address:
                        print("--usb or --address, not both", file=sys.stderr)
                        return 1
                    from fivedx_motion.transport import serial_address

                    address = serial_address(args.usb, args.board)
                th.settings.platforms = [*others, Platform(args.id, str(Path(args.profile).expanduser().resolve()), address,
                                                           "simulation" if args.simulate else "")]
                problems = [x for x in th.check_platforms() if x.startswith(args.id + ":")]
                if problems:
                    print("\n".join(problems), file=sys.stderr)
                    return 1
            th.save()
            print(f"{th.file}: " + (", ".join(x.id for x in th.settings.platforms) or "no platform"))
            return 0
        if args.cmd == "up":
            th.up(controller=not args.no_controller)
            return print_status(th)
        if args.cmd == "down":
            ended = th.down()
            print("stopped: " + (", ".join(ended) or "nothing was running"))
            return 0
        if args.cmd == "status":
            return print_status(th)
        if args.cmd == "players":
            for path in th.player_files(args.address, args.count):
                print(path)
            return 0
        if args.cmd == "log":
            print(th.log_tail(args.which, 40))
            return 0
        client = th.client()
        if args.cmd == "add":
            prog_ = client.add_video(Path(args.video), Path(args.motion), args.title, args.projection, args.stereo,
                                     not args.no_loop, progress=print)
            print(f"video {prog_['programme_id']} \"{prog_['name']}\" is ready ({_time(prog_.get('duration_s'))})")
            return 0
        if args.cmd == "remove":
            client.remove(args.code)
            print(f"video {args.code} removed")
            return 0
        if args.cmd == "black":
            result = client.command("black_screen", enabled=args.state == "on")
        else:
            result = client.command(args.cmd, code=getattr(args, "code", None))
        print(f"{result.get('action', args.cmd)}: {result.get('result')}" + (f" - {result['detail']}" if result.get("detail") else ""))
        return 0 if result.get("result") in ("ok", "accepted") else 1      # PLAY is accepted: the devices then get ready
    except TheatreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
