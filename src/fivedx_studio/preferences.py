"""What the Editor remembers from one start to the next: its look, your folder, your platform, recent files.

One JSON file in your configuration folder. Nothing here needs the desktop toolkit: ``theatre`` reads your
folder from it too.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

ENV_FILE = "FIVEDX_PREFERENCES"
RECENT_LIMIT = 12


def default_path() -> Path:
    env = os.environ.get(ENV_FILE)
    if env:
        return Path(env).expanduser()
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "5Dx" / "editor.json"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "5Dx" / "editor.json"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "5dx" / "editor.json"


@dataclass
class Preferences:
    scheme: str = "dark"                    # "dark" or "light"
    accent: str = ""                        # the name of a colour; "": the Editor's own
    scale: float = 1.0                      # the size of everything
    menu_bar: bool = False                  # the classic menu bar above the window's own bar
    folder: str = ""                        # where the theatre, tools and platforms of yours go; "": ~/5Dx
    profile: str = ""                       # the platform of a new programme; "": the program's default
    recent: list[str] = field(default_factory=list)
    geometry: str = ""                      # the window's place and size (base64, from Qt)
    layout: dict[str, list[int]] = field(default_factory=dict)      # the sizes of its parts

    @classmethod
    def load(cls, path: Path | None = None) -> Preferences:
        """From the file; what is missing or unreadable is as at first."""
        out = cls()
        try:
            data = json.loads((path or default_path()).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return out
        if isinstance(data, dict):
            for f in fields(cls):
                value, usual = data.get(f.name), getattr(out, f.name)
                if isinstance(value, int) and isinstance(usual, float) and not isinstance(value, bool):
                    value = float(value)
                if type(value) is type(usual):
                    setattr(out, f.name, value)
        out.recent = [str(p) for p in out.recent if isinstance(p, str)][:RECENT_LIMIT]
        out.layout = {str(k): v for k, v in out.layout.items() if isinstance(v, list) and all(isinstance(n, int) for n in v)}
        return out

    def save(self, path: Path | None = None) -> None:
        """A folder that cannot be written is no reason to stop anything."""
        target = path or default_path()
        with contextlib.suppress(OSError):
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            part.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            part.replace(target)

    def remember(self, path: str | Path) -> None:
        name = str(Path(path).expanduser().resolve())
        self.recent = [name, *(p for p in self.recent if p != name)][:RECENT_LIMIT]

    def recent_files(self) -> list[Path]:
        return [p for p in map(Path, self.recent) if p.is_file()]


def own_folder() -> Path:
    """The folder for everything of yours: the theatre, the settings of tools, platforms."""
    chosen = Preferences.load().folder
    return Path(chosen).expanduser() if chosen else Path.home() / "5Dx"
