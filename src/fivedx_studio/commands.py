"""Everything ``5dx`` can do on the command line, as data for the Editor's Tools window.

The functions, their options, the explanations and the allowed values are read from the command line's own
parsers. So the window cannot fall behind: a command or an option added there is in the window at once
(tests/studio/test_commands.py also asks for a plain title for it). Added here is only what a parser does
not know: titles in plain words, which files an option means, what runs until it is stopped, and the keys
a running function takes.

No Qt in this module.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import shlex
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from functools import cache
from typing import Any


@dataclass(frozen=True)
class Part:
    """One group of commands: ``5dx <name> …``."""

    name: str
    title: str
    module: str
    about: str


PARTS = (
    Part("controller", "Motion platform", "fivedx_motion.cli", "Platform profiles, single movements, dry runs, simulated boards, the show service"),
    Part("extract", "Motion from video", "fivedx_extractor.cli", "Motion files from videos without the timeline, and their check"),
    Part("fx", "Effects and DMX", "fivedx_fx.cli", "Effects in files, the venue's devices, DMX in and out"),
    Part("live", "Live show: games, picture, sound", "fivedx_live.cli", "Motion and effects from a running game (telemetry), a picture or sound"),
    Part("play", "Interactive show", "fivedx_play.cli", "Seats that take part: sessions, scores, questions, the plug-in for a game"),
    Part("stream", "Streaming", "fivedx_stream.cli", "Videos for headsets, tablets and browsers on the network"),
    Part("theatre", "Theatre on this computer", "fivedx_studio.theatre", "The Control Server and this computer's platforms: start, videos by code, playback"),
    Part("server", "Control Server", "fivedx_server.cli", "Accounts, device keys, backup and settings of the Control Server"),
)

# the plain name of every command (the parser's own help is shown below it)
TITLES: dict[tuple[str, ...], str] = {
    ("controller", "check-platform"): "Check a platform profile",
    ("controller", "geometry"): "Work out the geometry from your measurements",
    ("controller", "ik"): "Actuator positions for a pose",
    ("controller", "nudge"): "Move one actuator a little",
    ("controller", "pose"): "Move the platform to a pose",
    ("controller", "play-local"): "Dry run: play a motion file on a simulated platform",
    ("controller", "motion-info"): "What is in a motion file?",
    ("controller", "ports"): "USB ports and boards",
    ("controller", "esp32-sim"): "Simulated ESP32 board",
    ("controller", "modbus-sim"): "Simulated Modbus device",
    ("controller", "udp-sim"): "Simulated UDP device",
    ("controller", "check-config"): "Check the show service's settings file",
    ("controller", "run"): "Run the show service",
    ("controller", "test-vectors"): "Test data of the ESP32 motion link",
    ("extract", "info"): "What kind of video is this?",
    ("extract", "generate"): "Make a motion file from a video in one go",
    ("extract", "validate"): "Check a motion file against a platform",
    ("extract", "settings"): "Write the analysis settings to a file",
    ("extract", "profiles"): "The platform examples in this program",
    ("fx", "info"): "What effects are in a file?",
    ("fx", "embed"): "Put effects into a motion file",
    ("fx", "extract"): "Copy the effects out of a motion file",
    ("fx", "strip"): "Remove the effects from a motion file",
    ("fx", "check"): "Check a programme's effects against a venue",
    ("fx", "play"): "Play a programme's effects on the devices",
    ("fx", "fire"): "Switch one device on for a moment",
    ("fx", "blackout"): "Blackout: everything off",
    ("fx", "monitor"): "Watch the DMX that arrives here",
    ("fx", "devices"): "Sound outputs and serial ports",
    ("fx", "nodes"): "Ask the ESP32 effects boards",
    ("fx", "fixtures", "search"): "Fixture library: search a device",
    ("fx", "fixtures", "show"): "Fixture library: a device's channels",
    ("fx", "fixtures", "entry"): "Fixture library: a device as patch entry",
    ("fx", "fixtures", "library"): "Fixture library: add a device file",
    ("fx", "example-patch"): "Write an example venue patch",
    ("fx", "check-patch"): "Check a venue patch, list its DMX addresses",
    ("fx", "ready"): "Is the venue ready?",
    ("fx", "test-vectors"): "Test data of the ESP32 effects link",
    ("live", "run"): "Run a live show",
    ("live", "monitor"): "Watch what a game or picture sends",
    ("live", "check"): "Check a live show's settings",
    ("live", "sim"): "Play the game's part (a made-up drive)",
    ("live", "sources"): "Games and other sources, and what to switch on",
    ("live", "example-config"): "Write an example live.toml",
    ("live", "devices"): "Sound inputs and screens",
    ("live", "calibrate"): "Measure the delay of a picture",
    ("live", "sender"): "Sender for your own experience",
    ("live", "info"): "What is in a recorded session?",
    ("live", "convert"): "Make a programme from a recorded session",
    ("live", "align"): "Find where a video begins in a session",
    ("play", "run"): "Run an interactive show",
    ("play", "check"): "Check an interactive show's settings",
    ("play", "bots"): "Simulated players (and a simulated game)",
    ("play", "status"): "What the session is doing",
    ("play", "send"): "Send one message to the session",
    ("play", "addon"): "Interaction plug-in for a Godot game",
    ("play", "example-config"): "Write an example play.toml",
    ("play", "blocks"): "The logic blocks and their settings",
    ("stream", "serve"): "Stream videos to the devices on the network",
    ("stream", "check"): "Will browsers play this video?",
    ("stream", "prepare"): "Make a video ready for streaming",
    ("stream", "test-video"): "Make a test video: are the screens in step?",
    ("stream", "probe"): "Test the network with simulated viewers",
    ("stream", "control"): "Remote control of a running stream",
    ("stream", "cert"): "Certificate for https",
    ("theatre", "up"): "Start the theatre",
    ("theatre", "down"): "Switch the theatre off",
    ("theatre", "status"): "What is running?",
    ("theatre", "init"): "Make the theatre's folder",
    ("theatre", "platform"): "Add, change or remove a platform",
    ("theatre", "effects"): "Effects with the show: the patch, off, on",
    ("theatre", "add"): "Add a video",
    ("theatre", "remove"): "Remove a video",
    ("theatre", "play"): "Play a video by its code",
    ("theatre", "pause"): "Pause",
    ("theatre", "resume"): "Resume",
    ("theatre", "stop"): "Stop",
    ("theatre", "sync"): "Bring every device back to the clock",
    ("theatre", "black"): "Black screens on or off",
    ("theatre", "players"): "Setup files for the VR players",
    ("theatre", "let-in"): "Let a VR player join",
    ("theatre", "log"): "Read a log",
    ("server", "user", "list"): "Accounts: list",
    ("server", "user", "add"): "Accounts: add",
    ("server", "user", "passwd"): "Accounts: new password",
    ("server", "user", "role"): "Accounts: change the role",
    ("server", "user", "disable"): "Accounts: lock",
    ("server", "user", "enable"): "Accounts: unlock",
    ("server", "device-key"): "Keys for devices",
    ("server", "backup"): "Back up the server",
    ("server", "restore"): "Restore a backup",
    ("server", "check-config"): "Check the server's settings file",
    ("server", "init"): "Make the data folder and the first account",
    ("server", "serve"): "Run the Control Server alone",
    ("server", "schema"): "Protocol description (JSON schema)",
}

# these run until they are stopped (all others end by themselves)
RUNS = {("controller", "run"), ("controller", "esp32-sim"), ("controller", "modbus-sim"), ("controller", "udp-sim"), ("fx", "play"), ("fx", "monitor"),
        ("live", "run"), ("live", "monitor"), ("live", "sim"), ("play", "run"), ("play", "bots"), ("stream", "serve"), ("server", "serve")}
DEVELOPER = {("controller", "test-vectors"), ("fx", "test-vectors"), ("server", "schema")}
# single keys a running function takes, as in the terminal: (key, what the button says)
_LIVE_KEYS = ((" ", "Hold / release"), ("-", "Weaker"), ("+", "Stronger"), ("e", "Go on after a fault"), ("r", "Record / save"))
KEYS: dict[tuple[str, ...], tuple[tuple[str, str], ...]] = {
    ("live", "run"): _LIVE_KEYS,
    ("live", "monitor"): (("r", "Record / save"),),
    ("play", "run"): (("s", "Start"), ("p", "Pause / resume"), ("x", "End"), ("r", "Reset"), (" ", "Hold / release"), ("-", "Weaker"), ("+", "Stronger"),
                      ("e", "Go on after a fault")),
}

VIDEO = "Video (*.mp4 *.m4v *.mov *.mkv *.webm *.ogv *.avi)"
MOTION = "Motion file (*.motion)"
EFFECTS = "Effects or motion file (*.fx.json *.motion)"
PROFILE = "Platform profile (*.toml)"
PATCH = "Venue patch (*.toml)"
TOML = "Settings file (*.toml)"
SESSION = "Recorded live session (*.5dlive)"
JSON = "JSON file (*.json)"
TEXT = "Text file (*.txt)"
PEM = "Certificate or key (*.crt *.key *.pem)"
ARCHIVE = "Backup (*.tar.gz)"

# options that mean files: the way they are asked for, and the kinds of files offered
OPEN, SAVE, FOLDER, PATHS = "open", "save", "folder", "paths"
_FILES: dict[str, tuple[str, str]] = {
    "video": (OPEN, VIDEO), "motion": (OPEN, MOTION), "effects": (OPEN, EFFECTS), "fx": (OPEN, EFFECTS), "programme": (OPEN, EFFECTS),
    "profile": (OPEN, PROFILE), "platform": (OPEN, PROFILE), "patch": (OPEN, PATCH), "config": (OPEN, TOML), "settings": (OPEN, JSON), "report": (SAVE, JSON),
    "password_file": (OPEN, TEXT), "cert": (OPEN, PEM), "cert_key": (OPEN, PEM), "archive": (OPEN, ARCHIVE), "paths": (PATHS, VIDEO), "folder": (FOLDER, ""),
}
_FILES_OF: dict[tuple[str, ...], tuple[str, str]] = {          # (part, path…, option)
    ("extract", "validate", "file"): (OPEN, MOTION), ("controller", "motion-info", "file"): (OPEN, MOTION), ("controller", "play-local", "file"): (OPEN, MOTION),
    ("fx", "info", "file"): (OPEN, EFFECTS), ("fx", "check", "file"): (OPEN, EFFECTS), ("fx", "play", "file"): (OPEN, EFFECTS),
    ("live", "info", "file"): (OPEN, SESSION), ("live", "convert", "file"): (OPEN, SESSION), ("live", "align", "file"): (OPEN, SESSION),
    **{("live", c, "file"): (OPEN, "Recorded session or video (*.5dlive *.mp4 *.mov *.mkv *.webm *.avi)") for c in ("run", "monitor", "check", "calibrate")},
    ("live", "run", "record"): (SAVE, SESSION), ("live", "monitor", "record"): (SAVE, SESSION),
    ("extract", "generate", "output"): (SAVE, MOTION), ("extract", "settings", "output"): (SAVE, JSON), ("controller", "test-vectors", "output"): (SAVE, TEXT),
    ("fx", "embed", "output"): (SAVE, MOTION), ("fx", "strip", "output"): (SAVE, MOTION), ("fx", "extract", "output"): (SAVE, "Effects file (*.fx.json)"),
    ("fx", "example-patch", "output"): (SAVE, PATCH), ("fx", "ready", "output"): (SAVE, TEXT), ("fx", "test-vectors", "output"): (SAVE, TEXT),
    ("fx", "fixtures", "library", "add"): (PATHS, "Open Fixture Library file (*.json)"),
    ("live", "example-config", "output"): (SAVE, TOML), ("live", "convert", "output"): (SAVE, MOTION), ("live", "sender", "output"): (SAVE, "All files (*)"),
    ("stream", "prepare", "source"): (OPEN, VIDEO), ("stream", "prepare", "output"): (SAVE, "MP4 video (*.mp4)"),
    ("stream", "test-video", "output"): (SAVE, "Video (*.mp4 *.webm)"), ("stream", "cert", "output"): (FOLDER, ""),
    ("play", "example-config", "output"): (SAVE, TOML), ("play", "addon", "output"): (FOLDER, ""),
    ("server", "schema", "output"): (SAVE, JSON), ("server", "backup", "output"): (SAVE, ARCHIVE),
}

# names of options where the option's own name is no good label
LABELS: dict[str, str] = {
    "accel": "Acceleration", "address": "Address", "allow_violations": "Write it even if the check fails", "archive": "Backup", "audio_channels": "Sound channels", "axis": "Directions",
    "base_pair_angle": "Base pair angle (°)", "base_radius": "Base radius (m)", "bass": "With bass track", "bind": "Listen on", "bitrate": "Mbit a second", "bench": "For one PC",
    "by": "How far", "cert": "Certificate", "cert_key": "Private key", "code": "Code", "config": "Settings file", "count": "Players", "device_ids": "Devices", "dmx_ports": "DMX lines",
    "effect": "Used for", "end": "To second", "every": "Status every (s)", "esp32": "For ESP32 boards", "file": "File", "find": "Look on the whole network", "fixture": "Device", "flat_out": "As fast as it goes",
    "folder": "Theatre folder", "follow": "Follow a Control Server", "force": "Overwrite", "fps": "Pictures a second", "fx": "Effects file", "fx_port": "Effects port", "gain": "Strength", "game": "Also play the game",
    "height": "Height (pixels)", "hfov": "Field of view (°)", "hold": "Start held", "horn_length": "Horn length (m)", "host": "Address", "id": "Name", "insecure": "Accept any certificate", "json": "As JSON",
    "key": "Key", "kind": "Kind", "legs": "Actuators", "level": "Level (0 to 1)", "loop": "Again and again", "max_rate": "Flashes a second", "max_viewers": "Most viewers", "motion": "Motion file", "names": "Names and addresses",
    "neutral_length": "Leg length at neutral (m)", "network": "Network (Mbit/s)", "no_bass": "Without bass", "no_content": "Without the videos", "no_controller": "Server only", "no_effects": "Without effects",
    "no_hash": "Skip the checksum", "no_library": "Only the show", "no_loop": "Play once", "no_multicast": "Unicast only", "no_outputs": "Logic only", "no_scenes": "Do not look for scenes",
    "no_signal_loss": "Skip the signal-loss test", "no_sound": "No sound here", "off": "All off now", "offset": "Video begins at (s)", "on": "On again", "operator": "Send as operator", "output": "Write to", "password_file": "Password file", "password_stdin": "Password",
    "patch": "Venue patch", "paths": "Videos or folders", "platform": "Platform profile", "platform_id": "Board number", "platform_pair_angle": "Platform pair angle (°)", "platform_radius": "Platform radius (m)",
    "platforms": "Platforms", "platforms_earlier": "Platforms earlier (s)", "play": "Start at once", "players": "VR players", "position": "At second", "press_every": "Button every (s)", "print": "Only show the command", "print_ffmpeg": "Only show the command",
    "profile": "Platform profile", "programme": "Programme", "programme_id": "Code", "quiet": "No status lines", "rate": "Per second", "realtime": "In real time", "record": "Record to", "remove": "Remove it",
    "report": "Report file", "rod_length": "Rod length (m)", "rotary": "Servo arms", "rotation_centre": "Rotation centre", "scope": "Where", "seconds": "Seconds", "seed": "Random seed", "server": "Control Server",
    "servo_travel": "Servo travel (°)", "settings": "Settings file", "simulate": "Simulated platform", "size": "Size", "source": "Source", "start": "Start", "start_lead": "Lead (s)", "state": "Screens",
    "status_interval": "Status every (s)", "stereo": "Stereo", "strict": "Strict", "stroke_mm": "Stroke (mm)", "timeout_ms": "Park after (ms)", "to": "Send to", "transcode": "Re-encode", "url": "Address",
    "usb": "USB port", "user": "Account", "username": "Account", "value": "Number", "value_text": "Value", "verbose": "Show the state", "viewers": "Viewers", "watchdog_ms": "Park after (ms)", "what": "Message",
    "which": "Log of", "window": "Show in a window", "words": "Words",
}
_LABELS_OF: dict[tuple[str, ...], str] = {
    ("extract", "generate", "rate"): "Samples a second", ("controller", "play-local", "rate"): "Steps a second", ("live", "sim", "rate"): "Packets a second", ("live", "sim", "format"): "Game",
    ("live", "convert", "start"): "From second", ("fx", "play", "start"): "From second", ("controller", "pose", "hold"): "Stay (s)", ("controller", "nudge", "hold"): "Stay (s)", ("controller", "nudge", "by"): "How far",
    ("live", "convert", "file"): "Session", ("live", "align", "file"): "Session", ("live", "info", "file"): "Session", ("stream", "prepare", "source"): "Video", ("fx", "fixtures", "show", "output_number"): "Output number",
    ("fx", "fixtures", "entry", "output_number"): "Output number", ("fx", "fixtures", "library", "add"): "Device files", ("fx", "play", "output"): "Send as", ("fx", "fire", "output"): "Send as", ("fx", "blackout", "output"): "Send as",
    ("play", "send", "name"): "Name", ("stream", "control", "video"): "Video or on/off", ("play", "addon", "force"): "Even without a project", ("fx", "embed", "force"): "Even if the lengths differ",
    ("play", "bots", "start"): "Start the session", ("play", "run", "start"): "Start the session", ("theatre", "platform", "profile"): "Platform profile", ("theatre", "effects", "remove"): "No effects", ("fx", "extract", "output"): "Effects file",
    ("stream", "cert", "output"): "Folder", ("play", "addon", "output"): "Game project", ("stream", "control", "url"): "Stream address", ("play", "status", "url"): "Session address",
    ("play", "send", "url"): "Session address", ("play", "bots", "url"): "Session address", ("server", "serve", "host"): "Listen on", ("fx", "nodes", "host"): "Boards",
}
# not hidden behind "More settings" although they may be left out
_MAIN = {"config", "source", "platform", "platforms", "patch", "port", "file", "gain", "simulate", "output", "profile", "programme_id", "projection", "stereo", "title", "video", "effects", "key", "game", "start",
         "rotary", "horn_length", "rod_length", "legs", "neutral_length", "platform_radius", "usb", "board", "address", "remove", "id", "seat", "url", "add", "words", "find", "host", "names", "record", "transcode", "bench",
         "esp32", "hold", "to", "seconds", "no_content", "viewers", "position", "value_text", "programme", "password_stdin", "paths", "mode", "effect"}
# commands with many settings: just these first
_MAIN_OF: dict[tuple[str, ...], set[str]] = {
    ("live", "run"): {"config", "source", "port", "host", "platform", "simulate", "patch", "gain", "hold"},
    ("live", "monitor"): {"config", "source", "port", "host", "axis"},
    ("live", "check"): {"config", "source", "port", "host", "platform", "patch"},
    ("live", "calibrate"): {"config", "source", "file"},
    ("live", "convert"): {"file", "video", "platform", "programme_id", "output"},
    ("play", "run"): {"config", "simulate", "start", "hold"},
    ("play", "bots"): {"config", "game", "start", "key"},
    ("stream", "serve"): {"paths", "port", "title", "loop", "play", "follow"},
    ("extract", "generate"): {"video", "profile", "output", "programme_id", "projection", "stereo", "effects", "bass"},
    ("fx", "play"): {"file", "patch", "platforms", "loop"},
    ("fx", "ready"): {"patch", "platforms", "programme", "server", "user", "password_file"},
    ("controller", "esp32-sim"): {"platform", "port"},
    ("theatre", "effects"): {"patch", "off", "on", "remove"},
    ("fx", "fixtures", "entry"): {"fixture", "mode", "effect", "patch", "address", "universe", "scope"},
}


@dataclass(frozen=True)
class Field:
    """One option of a command, and how the window asks for it."""

    dest: str
    flags: tuple[str, ...]              # empty: a value by its place
    label: str
    help: str
    kind: str                           # flag yesno choice int float text pose repeat password open save folder paths
    required: bool = False
    default: str = ""                   # used when nothing is given; shown in the empty field
    choices: tuple[str, ...] = ()
    files: str = ""                     # the file dialog's filter
    many: bool = False                  # several values
    bare: bool = False                  # the option also makes sense without its value
    main: bool = True                   # False: behind "More settings"

    @property
    def flag(self) -> str:
        names = [x for x in self.flags if not (self.kind == "yesno" and x.startswith("--no-"))]
        return max(names, key=len) if names else ""


@dataclass(frozen=True)
class Command:
    part: Part
    path: tuple[str, ...]
    title: str
    help: str
    fields: tuple[Field, ...]
    before: tuple[Field, ...] = ()      # options that stand before the command's own name
    runs: bool = False                  # until it is stopped
    keys: tuple[tuple[str, str], ...] = ()
    developer: bool = False
    parser: argparse.ArgumentParser = field(compare=False, repr=False, default_factory=argparse.ArgumentParser)

    @property
    def id(self) -> tuple[str, ...]:
        return (self.part.name, *self.path)

    @property
    def all_fields(self) -> tuple[Field, ...]:
        return (*self.before, *self.fields)

    def argv(self, values: Mapping[str, Any]) -> list[str]:
        """The arguments after ``5dx`` for these values; what is empty is left out."""
        out = [self.part.name]
        for f in self.before:
            out += _arguments(f, values.get(f.dest))
        out += self.path
        for f in sorted(self.fields, key=lambda f: 0 if not f.flags else 2 if f.bare else 1):   # values by place first
            out += _arguments(f, values.get(f.dest))
        return out

    def problem(self, values: Mapping[str, Any]) -> str:
        """What the command line would say against these values, or ""."""
        for f in self.all_fields:
            if f.required and _empty(values.get(f.dest)):
                return f"{f.label} is missing."
        said = io.StringIO()
        try:
            with contextlib.redirect_stderr(said), contextlib.redirect_stdout(io.StringIO()):
                self.parser.parse_args(self.argv(values)[1:])
        except SystemExit:
            lines = [line for line in said.getvalue().strip().splitlines() if "error:" in line]
            return (lines[-1].split("error:", 1)[1].strip() if lines else "These settings do not go together.")
        return ""

    def text(self, values: Mapping[str, Any]) -> str:
        """The same as one would type it."""
        words = ["5dx", *self.argv(values)]
        return subprocess.list2cmdline(words) if sys.platform == "win32" else shlex.join(words)


def _empty(value: Any) -> bool:
    return value is None or value is False or value == "" or value == []


def _arguments(f: Field, value: Any) -> list[str]:
    if f.kind == "yesno":
        return [] if value is None else [f.flag if value else next(x for x in f.flags if x.startswith("--no-"))]
    if _empty(value):
        return []
    if value is True or f.kind == "password":
        return [f.flag]
    values = [str(v) for v in value] if isinstance(value, list | tuple) else [str(value)]
    if not f.flags:
        return values
    out: list[str] = []
    for v in values:                                    # a value such as -0.01,0,0 would be taken for an option
        out += [f"{f.flag}={v}"] if v.startswith("-") else [f.flag, v]
    return out


def _live_sources() -> tuple[str, ...]:
    from fivedx_live.sources import ORDER

    return tuple(ORDER)


def _live_formats() -> tuple[str, ...]:
    from fivedx_live.sources import INFOS, ORDER

    return tuple(name for name in ORDER if INFOS[name].port)


def choice_title(f: Field, value: str) -> str:
    """A choice in plain words: a live source by the name of its game."""
    if f.dest in ("source", "format"):
        from fivedx_live.sources import INFOS

        info = INFOS.get(value)
        if info is not None:
            return f"{info.title}   ({value})"
    return value


def source_note(name: str) -> str:
    """What to switch on in the game for a live source, in words."""
    from fivedx_live.sources import INFOS

    info = INFOS.get(name)
    if info is None:
        return ""
    return f"{info.title}: {info.games}.\nIn the game: {info.setup}" + (f"\nUDP port {info.port}." if info.port else "")


# choices a parser leaves open
_CHOICES: dict[tuple[str, ...], Callable[[], tuple[str, ...]]] = {
    **{("live", c, "source"): _live_sources for c in ("run", "monitor", "check", "calibrate")},
    ("live", "sim", "format"): _live_formats,
    ("server", "user", "add", "role"): lambda: ("VIEWER", "OPERATOR", "TECHNICIAN", "ADMIN"),
    ("server", "user", "role", "role"): lambda: ("VIEWER", "OPERATOR", "TECHNICIAN", "ADMIN"),
}


def _field(command: tuple[str, ...], a: argparse.Action, required: bool) -> Field:
    where = (*command, a.dest)
    choices = tuple(str(c) for c in a.choices) if a.choices else _CHOICES[where]() if where in _CHOICES else ()
    files, kind = "", "text"
    bare = a.nargs == "?" and bool(a.option_strings)
    many = a.nargs in ("*", "+") or isinstance(a, argparse._AppendAction)
    if isinstance(a, argparse.BooleanOptionalAction):
        kind = "yesno"
    elif a.nargs == 0:
        kind = "password" if a.dest == "password_stdin" else "flag"
        required = required or a.dest == "password_stdin"
    elif choices:
        kind = "choice"
    elif where in _FILES_OF or (a.dest in _FILES and not (command[0] == "theatre" and a.dest == "platform")):
        kind, files = _FILES_OF.get(where) or _FILES[a.dest]
        many = many or kind == PATHS
    elif a.dest == "pose":
        kind = "pose"
    elif many:
        kind = "repeat"
    elif a.type in (int, float):
        kind = "int" if a.type is int else "float"
    help_ = a.help or ""
    if "%" in help_:
        help_ = help_ % {"default": a.default, "prog": "5dx"}
    default = "" if a.default in (None, False, "", 0, 0.0) or isinstance(a.default, list) or kind in ("flag", "yesno") else str(a.default)
    label = _LABELS_OF.get(where) or LABELS.get(a.dest) or a.dest.replace("_", " ").capitalize()
    return Field(a.dest, tuple(a.option_strings), label, help_, kind, required, default, choices, files, many, bare,
                 required or not a.option_strings or a.dest in _MAIN_OF.get(command, _MAIN))


def _walk(parser: argparse.ArgumentParser, path: tuple[str, ...], text: str) -> Iterator[tuple[tuple[str, ...], argparse.ArgumentParser, str]]:
    groups = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if not groups:
        yield path, parser, text
    for group in groups:
        helps = {c.dest: c.help or "" for c in group._choices_actions}
        for name, sub in group.choices.items():
            yield from _walk(sub, (*path, name), helps.get(name) or text)


def _options(parser: argparse.ArgumentParser) -> list[argparse.Action]:
    skip = (argparse._HelpAction, argparse._VersionAction, argparse._SubParsersAction)
    return [a for a in parser._actions if not isinstance(a, skip) and a.help != argparse.SUPPRESS]


@cache
def commands(part: str) -> tuple[Command, ...]:
    """The commands of one part, in the order of TITLES (those without a title last). Empty: not installed here."""
    group = next(p for p in PARTS if p.name == part)
    try:
        parser: argparse.ArgumentParser = importlib.import_module(group.module).build_parser(f"5dx {part}")
    except ImportError:
        return ()
    found: list[Command] = []
    for path, sub, text in _walk(parser, (), ""):
        name = (part, *path)
        before = tuple(_field((part,), a, a.required) for a in _options(parser)) if sub is not parser else ()
        fields = tuple(_field(name, a, a.required and a.nargs != "?") for a in _options(sub))
        found.append(Command(group, path, TITLES.get(name, " ".join(path)), text, fields, before, name in RUNS, KEYS.get(name, ()), name in DEVELOPER, parser))
    order = list(TITLES)
    return tuple(sorted(found, key=lambda c: order.index(c.id) if c.id in TITLES else len(order)))


def every() -> tuple[Command, ...]:
    return tuple(c for p in PARTS for c in commands(p.name))


def find(*name: str) -> Command:
    """``find("live", "monitor")``"""
    for c in commands(name[0]):
        if c.id == name:
            return c
    raise KeyError(" ".join(name))
