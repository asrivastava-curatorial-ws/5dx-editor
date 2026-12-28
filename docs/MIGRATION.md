# Coming from an earlier version

* [From 5Dx Editor 5.x to 6.0](#from-5dx-editor-5x-to-60): a new window; install it, nothing else to do
* [From Extended 4D Editor 3.x to 5Dx Editor](#from-extended-4d-editor-3x-to-5dx-editor): every name is new, so
  each thing is brought over once
* [Earlier changes, as they were written](#earlier-changes-as-they-were-written)

## From 5Dx Editor 5.x to 6.0

The window is new. **Everything else stays as it is**: projects, `.motion` files and recorded sessions, venue patches,
your platforms and the theatre's folder (`~/5Dx`), the commands and their settings files, the Control Server's protocol
and data, the boards' firmware (2.0.0). 5Dx Player 5.1.0 still works; 6.0.0 plays films of its own, joins a theatre by
itself and plays 3D films from ordinary MP4 (while players 5.1.0 are in use, keep 3D programmes in `.ogv`). A programme exported by 6.0.0 plays on a show PC that
still runs 5.1 or 5.2, and the other way round.

### Installing it

* **Ubuntu, Mint, Debian**: there is a package now (INSTALL.md §1). If you had made links to an AppImage or to a Python
  environment, take them away first - they come before the package's own command:
  `rm ~/.local/bin/5dx ~/.local/bin/5dx-extract ~/.local/bin/5dx-motion ~/.local/share/applications/5dx-editor.desktop`
  (the ones you have; `type -a 5dx` shows what is found).
* **AppImage**: use the new file, delete the earlier one, make the links again (INSTALL.md §2).
* **Windows**: the installer replaces the earlier version.
* **Python environment**: `pip install --upgrade ".[studio]"` in the new folder (INSTALL.md §3).

### Where things are now

| 5.x | 6.0 |
|---|---|
| **1 Open…** | *Start*, or *Video ▸ Open a video…*; `Ctrl+O` as before |
| **2 Analyse video** | *Video ▸ Analyse the video* |
| **3 Check** and the *Validation* tab | the page *Check* |
| **4 Export .motion…** | *Check ▸ Export .motion…*; `Ctrl+E` as before |
| *Programme* tab: projection, stereo layout, field of view, programme ID, motion rate, analysis width | the page *Video* |
| *Programme* tab: platform profile, gains, tilt, washout, vibration, fades | the page *Motion*, in the cards *Platform*, *Strength*, *Character* |
| *Effects* tab | the page *Effects* |
| *Live* tab, **● LIVE**, **Blackout** (devices of the venue) | *Effects ▸ Try them on the devices*; **Live** (`Ctrl+L`) stands above the timeline, a red sign at the top while it is on |
| *Motion plots* | **Curves** (`C`) next to the timeline's buttons |
| *Server ▸ Control Server: videos by code, devices, the show…* | *Show ▸ Theatre* (`Ctrl+Shift+K` as before) |
| a `controller.toml` of your own, so that effects run with the theatre's films | no longer needed on one computer: *Show ▸ Theatre ▸ Effects ▸* **Choose…** |
| *Live ▸ Live show …*: choose the game, watch what it sends, settings | *Show ▸ Live*, with the figures, the platform and the operator's buttons on the page |
| *Live ▸ Interactive show …*: blocks and wires, run it, plug-in for a Godot game | *Edit ▸ Interactive* draws it (`Ctrl+Shift+I` as before), *Show ▸ Interactive* runs it and has the plug-in |
| *Live ▸ Stream …* | *Show ▸ Stream* |
| *Live ▸ Venue: patch, devices and DMX…* | *Show ▸ Venue* (`Ctrl+Shift+D` as before) |
| *Tools ▸ Platform examples and test…* | *Show ▸ Platforms* (`Ctrl+Shift+P` as before) |
| *Tools ▸ All functions…*, `Ctrl+K` | the sign `>_` at the top, **`Ctrl+Shift+F`**; `Ctrl+K` now finds anything: pages, menu entries, functions, recent files |
| the menu bar | the three lines at the top right (☰), with every entry it had; `Ctrl+M` puts the bar back above the window |
| windows of their own | pages; each can still stand in a window of its own (the sign at the right end of its heading) |

New keys: `Ctrl+1` *Edit*, `Ctrl+2` *Show*, `Ctrl+,` preferences. The look - dark or light, five colours, the size - and
the files used last are kept in one small file, `~/.config/5dx/editor.json` (Windows:
`%APPDATA%\5Dx\editor.json`).

For programs of your own that import this one: `fivedx_extractor.gui` (the earlier 3D view) is gone; the window is
`fivedx_studio.gui.main_window.StudioWindow` as before, the 3D view `fivedx_studio.gui.views`.

## From Extended 4D Editor 3.x to 5Dx Editor

5Dx Editor 5.1.0 is Extended 4D Editor 3.6.0 under new names. It does the same things in the same
way - but the names are in the commands, the files, the folders and the links to the boards and the
players, so **nothing of 3.x is used as it is**: each thing is brought over once, as described here.
(Extended 4D Editor was not in use in a theatre when the names changed; that is why nothing reads
the earlier names any more.)

### The names

| | Extended 4D Editor 3.x | 5Dx Editor 5.1 |
|---|---|---|
| the program and its player | Extended 4D Editor, Extended 4D Player | 5Dx Editor, 5Dx Player |
| commands | `fourdvr`, `fourdvr-server`, `fourdvr-motion`, `fourdvr-extract`; the window: `extended-4d-editor` (also `fourdvr-studio`, `fourdvr-extractor-gui`) | `5dx`, `5dx-server`, `5dx-motion`, `5dx-extract`; the window: `5dx-editor` |
| downloads | `Extended-4D-Editor-3.6.0…`, `Extended-4D-Player-2.0.0…` | `5Dx-Editor-5.1.0…`, `5Dx-Player-5.1.0…` |
| Python: what is installed, the packages inside | `extended-4d-editor`; `fourdvr_studio`, `fourdvr_motion`, `fourdvr_fx` … | `5dx-editor`; `fivedx_studio`, `fivedx_motion`, `fivedx_fx` … |
| environment variables | `FOURDVR_THEATRE`, `FOURDVR_CONFIG`, `FOURDVR_MODELS`, `FOURDVR_STREAM_KEY` … | `FIVEDX_THEATRE`, `FIVEDX_CONFIG`, `FIVEDX_MODELS`, `FIVEDX_STREAM_KEY` … |
| the theatre's folder | `~/Extended4D/theatre` | `~/5Dx/theatre` |
| scene models and fixture files of your own | `~/.local/share/extended-4d-editor/` (Windows: `%LOCALAPPDATA%\Extended 4D Editor\`) | `~/.local/share/5dx-editor/` (`%LOCALAPPDATA%\5Dx Editor\`) |
| services, their users and folders | `fourdvr-motion`, `fourdvr-server`, `fourdvr-stream`; `/etc/fourdvr…`, `/opt/fourdvr…`, `/var/lib/fourdvr…` | `fivedx-motion`, `fivedx-server`, `fivedx-stream`; `/etc/fivedx…`, `/opt/fivedx…`, `/var/lib/fivedx…` |
| the server's database | `fourdvr.sqlite3` | `fivedx.sqlite3` |
| project, live session | `.4dvr`, `.4dlive` | `.5dx`, `.5dlive` |
| what the files call themselves | `4D-VR-THEATRE-MOTION` (first bytes `4DVRMOT`), `4D-VR-THEATRE-EFFECTS`, `4D-VR-THEATRE-STUDIO-PROJECT`, `4D-LIVE-SESSION`, `4DVR-PLATFORM-ISO8855` | `5dx-motion` (first bytes `5DMOTION`), `5dx-effects`, `5dx-project`, `5dx-live-session`, `5dx-platform-iso8855` |
| the server's protocol | `4D-VR-THEATRE/1` | `5dx/1` |
| the links to the boards | packets beginning `4DMC`, `4DMS`, `4DFX`; firmware 1.x | `5DMC`, `5DMS`, `5DFX`; firmware 2.0.0 |
| firmware settings and libraries | `FDVR_…`; `fourdvr_link`, `fourdvr_io`, `fourdvr_fx` | `FIVEDX_…`; `fivedx_link`, `fivedx_io`, `fivedx_fx` |
| open live format, the hub's protocol | `"4dlive": 1` ("4DLIVE"), "4DPLAY" | `"5dlive": 1` ("5DLIVE"), "5DPLAY" |
| FlightGear | `fourdvr.xml`, lines beginning `4DFG1` | `fivedx.xml`, lines beginning `5DFG1` |
| Godot add-on | `addons/fourd_theatre`, autoload `FourD`, settings `fourd_theatre/…`, `--fourd-url` … | `addons/fivedx`, autoload `FiveDx`, settings `fivedx/…`, `--5dx-url` … |
| the player on a headset | `org.theatre4d.vrplayer` | `org.fivedx.player` |
| DMX source name (sACN) | "4D VR Theatre" | "5Dx" |

Not changed: what the program does and how it computes; the keys of platform profiles,
`theatre.toml`, `controller.toml`, `server.toml`, `live.toml`, `play.toml` and venue patches; the
extensions `.motion` and `.fx.json`; every port; everything in a packet after its first four bytes;
the devices' names (`VR-01`, `PLATFORM-01`); the server's web address and its API.

### What to do

1. **The program.**
   * AppImage: use `5Dx-Editor-6.0.0-x86_64.AppImage` (or the package for Ubuntu) and delete the earlier
     file; make symbolic links and the desktop entry again under the new names (INSTALL.md §2, APPIMAGE.md §1).
   * Python environment: `pip uninstall extended-4d-editor`, then install from the unzipped
     `5Dx-Editor` folder (INSTALL.md §3). The scene models move with
     `mv ~/.local/share/extended-4d-editor ~/.local/share/5dx-editor`.
   * Windows: uninstall *Extended 4D Editor* first. The installer of 5Dx Editor is another program
     to Windows and does not replace it.
   * In scripts of your own, `fourdvr` becomes `5dx` and `FOURDVR_…` becomes `FIVEDX_…`.
2. **Files** - `.motion`, `.fx.json`, projects (`.4dvr`) and live sessions (`.4dlive`) - are
   converted with the script at the end of this section. The motion samples, the effects and the
   analysis in them are not touched: only what the files call themselves.
3. **The theatre's folder.** `5dx theatre init` makes a new one, `~/5Dx/theatre`. Copy your
   `theatre.toml` from `~/Extended4D/theatre` over the new one (its keys are the same), start the
   theatre and add the videos again, each with its converted `.motion` file (`5dx theatre add`,
   or **Add a video…**). The server's data folder is not taken over: its motion files are in the
   earlier form. The devices' keys are new, because the server's secret is new - write the
   players' setup files again (`5dx theatre players`). To keep the keys, copy
   `server-data/secret.key` from the old folder into the new `server-data/` before the theatre is
   started for the first time.
4. **A show PC or a server PC with services.** Install as a new installation (INSTALL.md §4,
   CONTROL_SERVER.md §5): the unit, its user and its folders have new names. Copy
   `controller.toml`, `platforms/`, `effects/` and `keys/` from `/etc/fourdvr-motion` to
   `/etc/fivedx-motion` and change the paths in `controller.toml` that name the old folders
   (`cache_dir`). Then remove the earlier one:
   `sudo systemctl disable --now fourdvr-motion && sudo rm /etc/systemd/system/fourdvr-motion.service`,
   its folders `/opt/fourdvr-motion`, `/etc/fourdvr-motion`, `/var/lib/fourdvr-motion`, and its user
   (`sudo userdel fourdvr-motion`). The same for `fourdvr-server` and `fourdvr-stream`. A Control
   Server as a service starts with an empty data folder; add its programmes again.
5. **The boards.** Flash every ESP32 and Arduino with the firmware of this package (2.0.0;
   INSTALL.md, "ESP32 and Arduino firmware"). Settings you gave as build flags are renamed:
   `-D FDVR_PLATFORM_ID=2` is `-D FIVEDX_PLATFORM_ID=2`. Values you changed in `include/config.h`
   are entered again in the new file. A board that keeps a firmware 1.x does not answer.
6. **The players.** Install 5Dx Player 6.0.0 on every headset and PC and give each its
   `config.json` again (its keys are the same; `tools/provision_headset.sh` of the player does
   both on a headset). It is another app to the headset: remove the earlier one with
   `adb uninstall org.theatre4d.vrplayer`. The videos are downloaded once more.
7. **Programs of your own.**
   * A Godot game with the add-on: delete `addons/fourd_theatre`, write the new one with
     `5dx play addon -o YOUR_PROJECT`, switch the plug-in **5Dx** on, and replace `FourD.` by
     `FiveDx.` in your scripts; the settings are `fivedx/url`, `fivedx/seat`, `fivedx/role`,
     `fivedx/key`, `fivedx/auto_connect`.
   * A sender of the open live format: the key `"4dlive": 1` is `"5dlive": 1`
     (`5dx live sender godot|unity|python` writes new senders).
   * FlightGear: write the protocol file again (`5dx live sender flightgear -o fivedx.xml`) and
     start FlightGear with `--generic=socket,out,60,HOST,47011,udp,fivedx`.
   * A device or program that speaks the server's protocol itself: the protocol's name is
     `5dx/1`, also in the text the device key signs (PROTOCOL.md §3).
8. **DMX.** On the network the sender is now called "5Dx" and has a new sender id (CID). A console
   or node that chooses its source by name may need a look. A venue patch that sets `source_name`
   itself keeps what it says.
9. **Browsers.** The operator's page of the Control Server asks for the sign-in again; a phone in
   an interactive show chooses its seat again.

### The script for the files

Save it as `to5dx.py` and run it with the Editor's Python (`python3 to5dx.py ride.motion
ride.4dvr lap.4dlive`; with the AppImage, extracted once:
`squashfs-root/usr/python/bin/python3 to5dx.py …`). It was tried on a programme with effects and
a bass track, an effects file, a project and a recorded session of 3.6.0: 5.1.0 reads them, the
motion samples are the same bit for bit, and the project exports the motion it exported before.

```python
#!/usr/bin/env python3
"""Files of Extended 4D Editor 3.x for 5Dx Editor 5.1:    python3 to5dx.py FILE [FILE ...]

    NAME.motion    written again under its name; the file as it was is kept as NAME.motion.3x
    NAME.fx.json   the same (NAME.fx.json.3x)
    NAME.4dvr      a project: written as NAME.5dx, the old file stays
    NAME.4dlive    a live session: written as NAME.5dlive, the old file stays (needs NumPy)
"""
import json
import struct
import sys
from pathlib import Path

NAMES = {
    "4D-VR-THEATRE-MOTION": "5dx-motion",
    "4DVR-PLATFORM-ISO8855": "5dx-platform-iso8855",
    "4D-VR-THEATRE-EFFECTS": "5dx-effects",
    "4D-VR-THEATRE-STUDIO-PROJECT": "5dx-project",
    "4D-LIVE-SESSION": "5dx-live-session",
}


def renamed(x):
    if isinstance(x, dict):
        return {k: renamed(v) for k, v in x.items()}
    if isinstance(x, list):
        return [renamed(v) for v in x]
    return NAMES.get(x, x) if isinstance(x, str) else x


def compact(data, **how):
    return json.dumps(data, separators=(",", ":"), allow_nan=False, **how)


def motion(data):
    if data[:8] != b"4DVRMOT\0":
        raise ValueError("not a .motion file of Extended 4D Editor")
    major, minor, length = struct.unpack_from("<HHI", data, 8)
    header = compact(renamed(json.loads(data[16:16 + length])), sort_keys=True).encode()
    header += b" " * (-(16 + len(header)) % 8)
    return b"5DMOTION" + struct.pack("<HHI", major, minor, len(header)) + header + data[16 + length:]


def session(src, dst):
    import numpy as np

    with np.load(src, allow_pickle=False) as z:
        arrays = {name: z[name] for name in z.files}
    arrays["header"] = np.array(json.dumps(renamed(json.loads(str(arrays["header"])))))
    with open(dst, "wb") as fh:
        np.savez_compressed(fh, **arrays)


def keep(path):
    old = path.with_name(path.name + ".3x")
    if old.exists():
        raise ValueError(f"{old.name} is there already: this file was converted before")
    path.rename(old)
    return old


def convert(path):
    name = path.name.lower()
    if name.endswith(".motion"):
        new = motion(path.read_bytes())
        keep(path)
        path.write_bytes(new)
        return path
    if name.endswith(".fx.json"):
        new = compact(renamed(json.loads(path.read_text(encoding="utf-8")))) + "\n"
        keep(path)
        path.write_text(new, encoding="utf-8")
        return path
    if name.endswith(".4dvr"):
        out = path.with_suffix(".5dx")
        out.write_text(compact(renamed(json.loads(path.read_text(encoding="utf-8")))) + "\n", encoding="utf-8")
        return out
    if name.endswith(".4dlive"):
        out = path.with_suffix(".5dlive")
        session(path, out)
        return out
    raise ValueError("not a .motion, .fx.json, .4dvr or .4dlive file")


if __name__ == "__main__":
    failed = 0
    for arg in sys.argv[1:]:
        try:
            print(f"{arg} -> {convert(Path(arg))}")
        except (OSError, ValueError, KeyError, struct.error) as exc:
            failed = 1
            print(f"{arg}: {exc}", file=sys.stderr)
    sys.exit(failed if len(sys.argv) > 1 else 2)
```

A project names its video and its `.motion` file by their paths: leave them where they are, or
next to the project.

# Earlier changes, as they were written

The sections below are kept as they were written for the versions they belong to. They tell what
changed from one version of Extended 4D Editor (and of the programs before it) to the next, and
they name everything as it was called then: `fourdvr`, `.4dvr`, firmware 1.x. Nothing in them
has to be done for 5Dx Editor 5.1.

* [From Extended 4D Editor 3.5](#from-extended-4d-editor-35)
* [From Extended 4D Editor 3.4](#from-extended-4d-editor-34)
* [From Extended 4D Editor 3.3](#from-extended-4d-editor-33)
* [From Extended 4D Editor 3.2](#from-extended-4d-editor-32)
* [From Extended 4D Editor 3.1](#from-extended-4d-editor-31)
* [From Extended 4D Editor 3.0](#from-extended-4d-editor-30)
* [From 4D VR Theatre Studio 2.0](#from-4d-vr-theatre-studio-20)
* [From Motion Extractor 1.1 and Motion Controller 1.0](#from-motion-extractor-11-and-motion-controller-10)

## From Extended 4D Editor 3.5

Replace the AppImage (`Extended-4D-Editor-3.6.0-x86_64.AppImage`) or update the installation.
Everything of 3.5 keeps working as it is; 3.6 adds one thing: an Arduino can be the board of a
platform on servo arms ([SERVO_ARMS.md](SERVO_ARMS.md) §3).

* Profiles and `theatre.toml` need no change. `serial:///dev/ttyUSB0?baud=921600` means an ESP32
  as before; the new way to write it is `serial:///dev/ttyUSB0?board=esp32`, and an Arduino is
  `serial:///dev/ttyACM0?board=arduino`. The Control Server window shows a serial address as a
  port and a board, and writes it back in the new form when the platform is changed there.
* ESP32 boards need no new firmware: 1.5.0 differs from 1.4.0 only in the Arduino build. A serial
  address with an option other than `board`, `baud` and `settle` was ignored before and is now
  refused when the profile is read.
* The players: Extended 4D Player 2.0.0 (headsets, and Windows and Linux PCs for screens, domes
  and PC VR) or VR Player 1.x; the Control Server serves both.

## From Extended 4D Editor 3.4

Replace the AppImage (`Extended-4D-Editor-3.5.0-x86_64.AppImage`) or update the installation.
Everything of 3.4 keeps working as it is; 3.5 adds two things.

* **The Control Server is inside** ([CONTROL_SERVER.md](CONTROL_SERVER.md)). A Control Server 1.0
  that runs on a server PC can stay there: nothing in its protocol, API or database changed, and the
  show service connects to it as before. To move it into this package, stop it and point the new one
  at its data: `fourdvr server -c /etc/fourdvr/server.toml serve` reads the same `server.toml` and the
  same data folder (make a backup first: `fourdvr-server backup`). The Editor's Control Server window
  keeps a theatre of its own in `~/Extended4D/theatre`; it does not look for an installed server.
* **Servo arms** ([SERVO_ARMS.md](SERVO_ARMS.md)): a new kind of profile (`[actuators] type =
  "rotary"`) and firmware 1.4.0 with the `-servo` environments. Profiles of linear actuators and
  boards with firmware 1.0.0–1.3.0 are untouched; a show service or Editor before 3.5 refuses a
  servo profile (it misses `min_length`).
* The extras `studio`, `all` and `dev` now install FastAPI, Uvicorn and SQLAlchemy as well (the
  Control Server); the plain installation and `show` do not.

## From Extended 4D Editor 3.3

Replace the AppImage (`Extended-4D-Editor-3.4.0-x86_64.AppImage`; a desktop entry or links that
name the old file need the new name) or update the installation (`pip install --upgrade
".[studio]"` / `".[show]"`). Profiles, configurations, files and boards keep working as they are.

3.4 drives electric, hydraulic and pneumatic platforms, with 2 to 6 actuators, through an ESP32
board, Modbus TCP or UDP ([ACTUATORS.md](ACTUATORS.md)). What to know:

* **`driver = "servo_electric"`** is now called `"esp32"`; the old name is still read. `driver`
  names the link; the kind of actuator is the new key `actuator` (`electric` by default). A profile
  that says `driver = "hydraulic"` or `"pneumatic"` (refused before) is refused with a message that
  says which keys to write.
* **The ESP32 link is 1.1, the firmware 1.3.0.** Boards with 1.0.0–1.2.0 keep working with 3.4
  (they report no capabilities, so the new checks are skipped), and a board with 1.3.0 and six
  actuators works with an older show service. Rebuild the firmware only for the new outputs,
  sensors, the ready input or fewer than six actuators.
* **With measured positions** (sensors on the board, `positions` of a Modbus device, `feedback` of a
  UDP device) the show service now stops and parks a platform whose actuator does not follow
  (`[supervision]`). The simulation driver reports measured positions too, so a simulated platform
  is supervised like a real one.
* An older show service or Editor refuses a profile with a new driver name (`esp32`, `modbus_tcp`,
  `udp`) or fewer than six actuators, and **ignores** the other new keys — it would drive an on/off
  or a supervised platform without them. Read such profiles only with 3.4 or later.

## From Extended 4D Editor 3.2

Replace the AppImage (`Extended-4D-Editor-3.4.0-x86_64.AppImage`; a desktop entry or links that
name the old file need the new name) or update the installation (`pip install --upgrade
".[studio]"` / `".[show]"`). That is all.

3.3 adds the interactive mode (`fourdvr play …`, [PLAY.md](PLAY.md)) with one new file, the show's
`play.toml`. Nothing else changes: no file format, no setting of an existing configuration.

**Only if you use the new mode:**

* **Seat buttons** need the firmware 1.2.0 on the boards that have them (built with
  `FDVR_INPUT_COUNT`, for example `wt32-eth01-buttons`). Boards with an older firmware keep working with 3.3 as they are, without
  buttons; a board with 1.2.0 works with a 3.2 show service (it ignores the new packet).
* **Questions in the headsets** need VR Player 1.1.0 with `play_url` and `seat` in its
  configuration. VR Player 1.0.0 plays films exactly as before.
* **Seat buttons during a film:** `buttons_to` in the `[effects]` section of the show service's
  `controller.toml`. A show service older than 3.3 refuses a configuration that has this key
  ("unknown key").
* The hub listens on TCP and UDP port 47020: open it in the show PC's firewall for the theatre's
  network.

## From Extended 4D Editor 3.1

Replace the AppImage (`Extended-4D-Editor-3.4.0-x86_64.AppImage`; a desktop entry or links that
name the old file need the new name) or update the installation (`pip install --upgrade
".[studio]"` / `".[show]"`). That is all.

3.2 adds the venue window, the fixture library and the venue check ([VENUE.md](VENUE.md)). No
file format changes and no new package is needed.

**One thing to know:** a patch written by the venue window, or with `fourdvr fx fixtures entry`,
holds keys an older show service does not know (`model`, `mode`, a channel's `name`) and refuses
("unknown key"). Update the show PC together with the workstation - or delete those three keys:
they are for people, the show plays the `channels`. A patch that was never touched by 3.2 is as
it was.

## From Extended 4D Editor 3.0

Replace the AppImage (`Extended-4D-Editor-3.4.0-x86_64.AppImage`) or update the installation
(`pip install --upgrade ".[studio]"` / `".[show]"`). That is all.

3.1 adds the live mode (`fourdvr live …`, [LIVE.md](LIVE.md)) with one file type, the recorded live
session (`.4dlive`), and streaming (`fourdvr stream …`, [STREAMING.md](STREAMING.md)). Nothing else
changes: the `.motion` and effects formats, projects, venue patches, controller configurations,
the show service, the ESP32 firmware (1.1.0) and the link protocols are those of 3.0, and no new
package is needed — both additions use what a 3.0 installation already has.

The show service and the live show drive the same boards. Run one of them at a time.

## From 4D VR Theatre Studio 2.0

Version 3.0 is the same program under a new name — **Extended 4D Editor** — with three additions:
the video's scenes are looked at and effects are drafted from them, the window is organised around
four buttons and one grouped timeline, and effects can go out through the ESP32 boards.

### What is renamed

| Before (2.0) | Now (3.0) |
|---|---|
| 4D VR Theatre Studio | Extended 4D Editor |
| `4D-VR-Theatre-Studio-2.0.0-x86_64.AppImage` | `Extended-4D-Editor-3.4.0-x86_64.AppImage` (454 MiB instead of 259 MiB: it contains the scene models) |
| Python distribution `fourdvr-studio` | `extended-4d-editor` — **uninstall the old one first:** `pip uninstall fourdvr-studio`, then `pip install ".[studio]"` (or `".[show]"`) |
| desktop launcher `fourdvr-studio` | `extended-4d-editor` (the old name still starts it) |
| `generation.generator` / `meta.generator` in files | `Extended-4D-Editor` (was `4D-VR-Theatre-Studio`) |
| ESP32 firmware 1.0.0 | 1.1.0: the actuator bridge as before, plus the optional effects node |

Not renamed: the commands (`fourdvr`, `fourdvr extract`, `fourdvr controller`, `fourdvr fx`,
`fourdvr-extract`, `fourdvr-motion`), the Python modules (`fourdvr_studio`, `fourdvr_extractor`,
`fourdvr_fx`, `fourdvr_motion`), the project format, the service and its directories, the sACN
source name.

### The window

| Before | Now |
|---|---|
| *Open video…*, *File ▸ Open project…*, *Open .motion file* | **1 Open…** takes any of the three |
| **1 Analyse, 2 Generate, 3 Process, 4 Validate**, *Run all*, then *Suggest effects* | **2 Analyse video** does all of it and drafts the effect lanes that are still empty |
| pressing *2 Generate* / *3 Process* after changing a gain | not needed: the motion follows half a second after a setting changes (`Ctrl+R`, *Motion ▸ Update the motion now*, for programmes over ten minutes) |
| *4 Validate*, and *Check against the venue patch* | **3 Check** does both |
| **5 Export .motion…** | **4 Export .motion…** |
| reference lanes *Translation* and *Rotation*; manual-motion lanes appear when used (`M` shows all) | group **Motion**: six axis lanes, always there, each showing its axis' motion with what you draw on top. `M` folds the group away |
| *+ Track* in the Effects tab | **+ Add effect** above the timeline |
| bass track settings in the Effects tab | options of the lane **Sound · bass** (click the lane) |
| the venue check needs a patch | without a patch the check uses the default limits of each effect type |
| inspector shows the selection | it also shows, for every lane, what the lane is and which limit applies to it; effect lanes have *Scale…* |

### What behaves differently

* **Effects are drafted by the analysis.** In 2.0 a freshly analysed video had no effects until
  you asked for suggestions. Now **2 Analyse video** fills the empty effect lanes. One `Ctrl+Z`
  removes the draft; *Motion ▸ Analyse the video again without drafting effects* analyses only.
  On the command line nothing changed: `extract generate` drafts effects only with
  `--effects suggest`.
* **Water, fog and scent are suggested now**, together with the new rain, heat, bubbles and snow —
  from scenes found in the picture and the sound ([SCENE_DETECTION.md](SCENE_DETECTION.md)). 2.0
  never suggested them. They are a draft to review; `--no-scenes` or *Look for effect scenes*
  switched off gives the suggestions of 2.0.
* **Four more effect names are built in:** `rain`, `heat`, `bubbles`, `snow`, each with default
  limits (EFFECTS_GUIDE.md §5).
  * If a venue patch already had fixtures with `effect = "bubbles"` or `"snow"` (venue-defined
    types in 2.0), those fixtures now receive the default limits for every limit value the patch
    does not set itself — for example a total of 60 s per show. Set the values you want in
    `[fixtures.limits]`; `fourdvr fx check-patch` prints the limits in force.
  * A show PC still running 2.0 treats the four names as venue-defined types: it plays them if its
    patch has such fixtures, but **without default limits**. Give those fixtures limits in the
    patch, or update the show PC.
* **`fourdvr fx check`** no longer requires `--patch` (without one: the default limits).
* A project saved by 3.0 also holds what was found in the video. 2.0 opens such a project and
  ignores that part; 3.0 opens 2.0 projects (analyse again to have scenes looked for).

### What is new and optional

* **Effects through ESP32 boards**: `protocol = "esp32"` in the venue patch
  (EFFECTS_GUIDE.md §3.1, [ESP32_EFFECTS_LINK.md](ESP32_EFFECTS_LINK.md)). Venues that send DMX
  from the PC change nothing. Boards that only move a platform keep their firmware.
* `fourdvr fx nodes`, `fourdvr fx example-patch --esp32`, `fourdvr fx test-vectors`,
  `fourdvr controller esp32-sim --dmx-ports … --audio-channels …`, `fourdvr extract generate --no-scenes`.

### Python API

| Before | Now |
|---|---|
| `fourdvr_studio.PRODUCT_NAME == "4D-VR-Theatre-Studio"` | `"Extended-4D-Editor"`; `PRODUCT_TITLE == "Extended 4D Editor"` |
| `StudioWindow.run_all()` | still there; it is `analyse_all()` |
| `StudioWindow.run_preflight()` returned nothing | returns `(summary, number of devices limited)` |
| `StudioWindow.open_video_dialog()`, `open_motion_dialog()`, `open_project_dialog()` | `open_dialog()`; `open_path(path)` opens any of the three kinds |
| — | `fourdvr_extractor.scene`, `fourdvr_fx.bridge`, `fourdvr_fx.preflight.default_patch`, `fourdvr_fx.patch.default_limits`, `StudioProject.scene` |

## From Motion Extractor 1.1 and Motion Controller 1.0

Version 2.0 put both products into one program and added 4D effects; version 3.0 is described
above. Coming straight from 1.x, both apply.

### What stays exactly as it is

| Item | Status |
|---|---|
| Control Server 1.0.0, VR Player | **no update needed.** The server validates, stores and distributes files with effects like any other `.motion` file (tested end to end, `integration/`) |
| existing `.motion` files | play unchanged. They are motion-only programmes |
| ESP32 actuator-bridge firmware 1.0.0, link protocol 1.0 | unchanged — no reflashing |
| server protocol `4D-VR-THEATRE/1` | unchanged (the show service adds an `effects` block to its STATUS details when effects are configured; the server passes it through) |
| platform profiles, controller configuration, device keys | unchanged. A configuration without `[effects]` behaves as before |
| motion | the extraction pipeline produces bit-identical motion from the same analysis; the show service's motion pipeline (limits, kinematics, link) is the 1.0.1 code. Checked against the 1.x releases with the roller-coaster test programme |
| commands | `fourdvr-extract …`, `fourdvr-motion …`, `fourdvr-extractor-gui` still exist |
| service | unit name `fourdvr-motion`, user `fourdvr-motion`, `/etc/fourdvr-motion`, `/var/lib/fourdvr-motion` keep their names |

### What 2.0 brought

| | |
|---|---|
| One program | `fourdvr` (the desktop application), `fourdvr extract`, `fourdvr controller`, `fourdvr fx`; one source package; **one AppImage** instead of two |
| The desktop application | the Motion Extractor window, restyled, with a timeline: motion, manual motion, effect tracks, the options of the selection, undo/redo, projects (`.4dvr`), live DMX output |
| Manual motion | intensity curve and per-axis curves with ready-made gestures, applied before the constraint stage |
| Effects | wind, water, air, fog, strobe, scent, seat vibration, raw DMX channels, any venue-defined type; bass track from the sound; suggestions from the analysis |
| Venue patch | DMX addresses, lead times and safety limits of a theatre's devices (TOML) |
| Outputs | sACN (E1.31), Art-Net, USB DMX (Enttec DMX USB Pro compatible), sound card for bass and seat vibration |
| Tools | `fourdvr fx info / embed / extract / strip / check-patch / check / play / fire / blackout / monitor / devices` |

### Workstation

Replace the old application with the Editor. As AppImages, or in separate virtual environments,
old and new can exist side by side; inside one Python environment uninstall the old package first
(both contain the `fourdvr_extractor` module):

```bash
# AppImage: delete 4D-VR-Theatre-Motion-Extractor-1.1.0-x86_64.AppImage, use Extended-4D-Editor-3.4.0-x86_64.AppImage
# pip:
pip uninstall fourdvr-motion-extractor
pip install ".[studio]"            # in the unzipped Extended-4D-Editor folder
```

| Before | Now |
|---|---|
| `fourdvr-extractor-gui` | `fourdvr` (the old name still starts it) |
| `fourdvr-extract generate …` | the same, or `fourdvr extract generate …` |
| `<Extractor AppImage> cli generate …` | `<Editor AppImage> extract generate …` |
| settings JSON (`--settings`) | unchanged |
| workflow buttons 1–7 | **1 Open… · 2 Analyse video · 3 Check · 4 Export**; Play is in the transport bar (Space) |
| an exported `.motion` file | the same file when the programme has no effects (`generation.generator` in the header now says `Extended-4D-Editor`) |

Existing `.motion` files can be opened in the Editor to add effects without the video
(**1 Open…**); the motion is copied bit-exactly.

### Show PC

See INSTALL.md §4 "Updating an installation …": install the new package into
the same environment, replace the unit file, restart. No configuration change. Effects stay off
until an `[effects]` section names a venue patch.

| Before | Now |
|---|---|
| `fourdvr-motion run -c controller.toml` | the same, or `fourdvr controller run -c controller.toml` |
| `pip install ".[serial]"` | `pip install ".[show]"` (serial + sound-card output); `[serial]` still exists |
| Motion Controller AppImage | the Editor AppImage: `…AppImage controller run -c …`; a symbolic link named `fourdvr-motion` to it behaves like the old AppImage |
| STATUS details | plus `effects` when configured |

The default installation (`pip install .`) of the show PC pulls in only NumPy, Pydantic and
websockets — no desktop toolkit, no video libraries.

### Python API

| Before | Now |
|---|---|
| `fourdvr_extractor.gui.app.MainWindow` | still importable; it is `fourdvr_studio.gui.main_window.StudioWindow` |
| `fourdvr_extractor.motionfile`, `.kinematics`, `.platform_config` | still importable; the single implementation is `fourdvr_motion.*` |
| `ExtractionProject.export(path)` | plus an optional `effects=` argument |
| `Analysis` | plus `luma` (picture brightness per analysed frame) |
| — | `fourdvr_fx` (effects), `fourdvr_studio.project.StudioProject`, `fourdvr_extractor.manual`, `.soundtrack`, `.suggest` |

## Versions that work together

| This program | Control Server | Player | Firmware | `.motion` |
|---|---|---|---|---|
| 5Dx Editor 6.0.0 | inside the Editor | 5Dx Player 6.0.0, 5.1.0 | 2.0.0 (ESP32, Arduino) | 1.0 (`5dx-motion`; effects optional) |
| 5Dx Editor 5.2.0, 5.1.0 | inside the Editor | 5Dx Player 6.0.0 (with a setup file), 5.1.0 | 2.0.0 (ESP32, Arduino) | 1.0 (`5dx-motion`; effects optional) |
| Extended 4D Editor 3.6.0, 3.5.0 | inside the Editor, or 1.0.0 | Extended 4D Player 2.0.0; VR Player 1.0.0, or 1.1.0 for questions in the headsets | as 3.4.0; servo arms: 1.4.0 or later; an Arduino: 1.5.0 | 1.0 (effects optional) |
| Extended 4D Editor 3.4.0 | 1.0.0 (films; an interactive show follows it only for questions inside a film) | 1.0.0; 1.1.0 for questions in the headsets | motion: 1.0.0 or later; effects through a board: 1.1.0 or later; seat buttons: 1.2.0 or later; analog outputs, valves, sensors, ready input, 2–5 actuators: 1.3.0 | 1.0 (effects optional) |
| Extended 4D Editor 3.3.0 | 1.0.0 (films; an interactive show follows it only for questions inside a film) | 1.0.0; 1.1.0 for questions in the headsets | motion: 1.0.0 or later; effects through a board: 1.1.0 or later; seat buttons: 1.2.0 | 1.0 (effects optional) |
| Extended 4D Editor 3.2.0 | 1.0.0 (not used by the live mode) | unchanged | motion: 1.0.0 or 1.1.0; effects through a board: 1.1.0 | 1.0 (effects optional) |
| Extended 4D Editor 3.1.0 | 1.0.0 (not used by the live mode) | unchanged | motion: 1.0.0 or 1.1.0; effects through a board: 1.1.0 | 1.0 (effects optional) |
| Extended 4D Editor 3.0.0 | 1.0.0 | unchanged | motion: 1.0.0 or 1.1.0; effects through a board: 1.1.0 | 1.0 (effects optional) |
| 4D VR Theatre Studio 2.0.0 | 1.0.0 | unchanged | 1.0.0 | 1.0 (effects optional) |

A show PC still running Motion Controller 1.0 plays files that contain effects as motion only.
A show PC still running Studio 2.0 plays files made with 3.0, with the note on the four new effect
names above.

The rows do not mix across the change of names: 5Dx Editor (5.1.0 and later) works with 5Dx Player 5.1.0 or later and
firmware 2.0.0 only, and reads `.motion` files of the rows below after they are converted (above).
