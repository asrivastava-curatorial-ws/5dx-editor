"""The platform examples that come with the program, and the small changes a test needs (another board, or none).

No Qt in this module.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import fivedx_extractor
from fivedx_motion.platform_config import PlatformConfig, PlatformConfigError, load_platform_config

FOLDER = Path(fivedx_extractor.__file__).resolve().parent / "profiles"
GROUPS = ("Servo models for the table", "Electric", "Hydraulic", "Pneumatic", "Simulated, no hardware")


@dataclass(frozen=True)
class Example:
    file: Path
    config: PlatformConfig
    group: str
    about: str                      # the comment at the top of the file

    @property
    def name(self) -> str:
        return self.config.name

    @property
    def board(self) -> str:
        return board_of(self.config)


def about(text: str) -> str:
    """The comment a profile begins with, without the comment signs."""
    lines = []
    for line in text.splitlines():
        if not line.startswith("#"):
            break
        lines.append(line[2:] if line.startswith("# ") else line[1:])
    return "\n".join(lines).strip()


def group_of(cfg: PlatformConfig) -> str:
    if cfg.driver == "simulation":
        return GROUPS[4]
    if Path(cfg.source).stem.startswith("servo-") or (cfg.geometry.arms is not None and float(cfg.geometry.arms.horn_length[0]) < 0.08):
        return GROUPS[0]
    return {"electric": GROUPS[1], "hydraulic": GROUPS[2], "pneumatic": GROUPS[3]}[cfg.actuator]


def board_of(cfg: PlatformConfig) -> str:
    """What the platform is connected to, in a few words."""
    if cfg.driver == "simulation":
        return "simulated"
    if cfg.driver == "modbus_tcp":
        return "Modbus TCP"
    if cfg.driver == "udp":
        return "UDP controller"
    if "board=arduino" in cfg.address:
        return "Arduino, USB"
    return "ESP32, USB" if cfg.address.startswith("serial:") else "ESP32, network"


def movement_of(cfg: PlatformConfig) -> str:
    kind = "servos" if cfg.actuators.rotary else "cylinders" if cfg.actuator != "electric" else "actuators"
    axes = "all six axes" if len(cfg.dof) == 6 else ", ".join(cfg.dof)
    return f"{cfg.legs} {kind}: {axes}" + (", on/off valves" if cfg.control == "onoff" else "")


@cache
def examples() -> tuple[Example, ...]:
    """The examples in this program, by group."""
    found = []
    for file in sorted(FOLDER.glob("*.toml")):
        try:
            cfg = load_platform_config(file)
        except (PlatformConfigError, OSError):
            continue
        found.append(Example(file, cfg, group_of(cfg), about(file.read_text(encoding="utf-8"))))
    return tuple(sorted(found, key=lambda e: (GROUPS.index(e.group), e.file.name)))


def with_board(text: str, address: str | None) -> str:
    """The same profile on another board: ``address`` as a profile writes it, or None for no board at all
    (simulated actuators). Everything else, comments included, stays as it is."""
    start = re.search(r"^\[platform\][^\n]*\n", text, re.M)
    if start is None:
        raise PlatformConfigError("no [platform] section")
    end = re.search(r"^\[", text[start.end():], re.M)
    stop = start.end() + (end.start() if end else len(text) - start.end())
    body = text[start.end():stop]
    if address is None:
        body = _set(_set(body, "driver", "simulation"), "address", "")
    else:
        body = _set(body, "address", address)
    return text[:start.end()] + body + text[stop:]


def _set(body: str, key: str, value: str) -> str:
    line = f'{key} = "{value}"'
    new, count = re.subn(rf"^{key}[ \t]*=.*$", lambda _m: line, body, count=1, flags=re.M)
    return new if count else f"{line}\n{body}"


# ------------------------------------------------------------------ the user's own profiles
def own_folder() -> Path:
    from .theatre import default_folder

    return default_folder().parent / "platforms"


def own_profiles() -> tuple[Example, ...]:
    """The profiles in the user's own folder; one that cannot be read is left out."""
    found = []
    for file in sorted(own_folder().glob("*.toml")):
        try:
            cfg = load_platform_config(file)
        except (PlatformConfigError, OSError):
            continue
        found.append(Example(file, cfg, "My platforms", about(file.read_text(encoding="utf-8"))))
    return tuple(found)


def own_copy(file: Path, text: str | None = None, replace: bool = False) -> Path:
    """An example as the user's own file (``text``: with these changes). An example inside the program must not
    be used by its path: an AppImage has a new one at every start. A copy that is there already is kept as it is,
    with its changes, unless ``replace``; a file that is not an example is used where it is."""
    if text is None:
        if file.parent != FOLDER:
            return file
        text = file.read_text(encoding="utf-8")
    target = own_folder() / file.name
    if replace or not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return target
