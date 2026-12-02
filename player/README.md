# 5Dx Player 5.1.0

The video player of the theatre that **5Dx Editor** runs. One program for every place a
picture is shown:

| Where | Build | How it shows the picture |
|---|---|---|
| Meta Quest 3/2, Pico 4 | `5Dx-Player-5.1.0-quest.apk`, `…-pico.apk` | in the headset (OpenXR) |
| a PC VR headset (SteamVR, Meta Quest Link, Monado …) | Windows or Linux, started with the *PC VR* start file | in the headset (OpenXR) |
| a screen or a projector | Windows or Linux | full screen on the screen you choose |
| a dome or a wrap-around screen | Windows or Linux, `"mode": "dome"` | a 180/360 video as a fisheye (domemaster) picture |

Every player follows the **Control Server** of the Editor (`5dx theatre`, the Control Server
window): all of them start at the same instant, stay within a few milliseconds of each other and
of the motion platforms, and keep playing if the network drops.

5Dx Player 5.1.0 is the player that was called *Extended 4D Player* in its version 2.0.0. It does
what 2.0.0 did under new names: the program, its Android package (`org.fivedx.player`), the
folder of its files (`5DxPlayer`), the protocol it speaks to the Control Server (`5dx/1`) and
the interactivity plug-in (`addons/fivedx`, autoload `FiveDx`). It works with 5Dx Editor
5.1.0 and not with the Editor's earlier versions; to a headset it is another app than its
predecessor (INSTALL.md, section 7).

* **Headsets, and Windows and Linux programs** (screens, projectors, domes and PC VR headsets). On a
  PC, MP4 is decoded by the FFmpeg add-on (EIRTeam.FFmpeg), so every layout plays from `.mp4` there.
* **The Editor's interactivity plug-in is built in** (`addons/fivedx`, the autoload
  `FiveDx`): the player shows the interactive hub's questions, and the viewer's keys and controller
  buttons are the seat's buttons. A scene of your own can be added to the player and use the same
  plug-in (`extra_scene`, below).
* **Modes** `headset`, `pcvr`, `flat` and `dome`, chosen in `config.json`.

A headset keeps its `config.json` and its downloaded videos when 5Dx Player is updated - as long
as the new APK is signed with the same key (INSTALL.md, section 7).

| | |
|---|---|
| Version | 5.1.0 (protocol `5dx/1` 1.0.0, motion format 1.0, interactive hub `5DPLAY` 1) |
| Engine | Godot **4.7** (4.6 is the oldest the OpenXR vendors add-on accepts), Compatibility renderer, OpenXR |
| Platforms | Android (Meta Quest 3/2, Pico 4); Windows 10/11 x86_64; Linux x86_64 |
| Licence | MIT (LICENSE); third-party parts in THIRD_PARTY.md |
| Needs at run time | the theatre's own network; no Internet, cloud or AI service |

## Videos: added once, at the Control Server

Nothing is copied to a player by hand. A video is added (or removed) once, at the Control Server -
in the Control Server window, or `5dx theatre add VIDEO MOTION` / `5dx theatre remove CODE`.
The server publishes it in its *manifest*; every player that is connected, or connects later,
downloads it in the background, checks it (SHA-256) and keeps it in its media folder. A video the
server no longer lists is deleted from the players (unless `keep_unlisted_media` is on). The
motion file belongs to the platforms; a player downloads it only with `motion_compensation` on.

Where a player keeps its videos:

* headset: `/sdcard/Android/data/org.fivedx.player/files/media/`
* Windows: `%APPDATA%\5DxPlayer\media\`; Linux: `~/.local/share/5DxPlayer/media/`
  (or `library_dir` in `config.json`, e.g. a large disk)

## What it does

* **Nine video layouts**: 2D, 3D SBS, 3D OU, 180 mono/SBS/OU, 360 mono/SBS/OU (VIDEO_FORMATS.md).
  * Headset: mono `.mp4` through the headset's hardware decoder; every layout as Ogg Theora `.ogv`.
  * PC: every layout from `.mp4` (H.264), `.mkv`/`.webm` (VP8/VP9) or `.ogv`.
* **Scheduled, synchronised playback.** PLAY carries a future `start_at` on the server's master
  clock; every player starts at that instant. Drift is corrected with small playback-rate changes
  (±3 % at most) and, above 250 ms, with a controlled seek (at most once per 5 s). Looping is
  seamless; another programme stops the current one first.
* **Media cache** as described above: background downloads that resume, SHA-256 checks, a free
  space check, corruption checks before every playback.
* **Network loss is not a show stop.** A player keeps playing on its own clock, reconnects,
  resynchronises and corrects its position without restarting.
* **BLACK_SCREEN** blanks the picture and mutes the sound; the programme keeps running.
* **Screens and domes**: full screen on the screen you choose (`screen`), F11 for a window. On a
  screen, drag the picture to look around a 180/360 video. In mode `dome`, a 180/360 video becomes
  a fisheye picture whose field of view, tilt and turn are set in `config.json` (and tried out live
  with the arrow keys, Page Up/Down, + and -).
* **Interactivity** (with `play_url`): the hub's questions appear in front of the viewer. Answer by
  looking at an answer (1.2 s) or looking and pulling a trigger; on a PC with the keys 1-4 or a
  click. The keys A-D, a game controller's A B X Y and the headset controllers' A B X Y are the
  seat's buttons: they answer an open question, otherwise the hub's logic blocks receive them.
* **Hidden diagnostics panel**: hold both grips for 3 s, or F3. Client ID, mode, server link,
  programme, state, position, drift, clock, cache, storage, XR, the hub link, the dome settings.
* **Status** to the Control Server every second (state, position, drift, clock, cache, storage).
* **Optional motion compensation** (off by default; CONFIGURATION.md first).

## Quick start

1. **Build** the APKs and the PC programs with the workflow in `.github/workflows/build.yml`
   (push the folder to a GitHub repository, then *Actions > build > Run workflow*; in the Editor's
   repository the folder is `player/` and the workflow *5Dx Player build*), or with Godot
   on your computer (BUILDING.md).
2. **Setup files**: on the theatre computer, `5dx theatre players` writes
   `~/5Dx/theatre/players/VR-01.json` … (name, server address, key) for each player.
3. **A headset**, connected by USB (INSTALL.md):

   ```sh
   tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-01.json \
       -a 5Dx-Player-5.1.0-quest.apk
   ```

4. **A PC**: unpack the Windows zip or the Linux tar.gz, copy `players/VR-02.json` next to the
   program as `config.json`, start `5Dx Player.exe` (screen) or
   `5Dx Player - PC VR.bat` (PC VR headset). `START-HERE.txt` in the folder says the same.
5. The players appear in the Control Server window and download the videos. **Play** starts all of
   them together with the platforms.

## The interactivity plug-in

The player contains the Editor's Godot add-on unchanged (`addons/fivedx`, plug-in "5Dx",
autoload `FiveDx`). With `play_url` (the address `5dx play run` prints as "game") and
`seat` in `config.json`, the player connects `FiveDx` to the hub as this seat's headset:

* the hub's questions appear in front of the video (PromptPanel); the answer goes back with
  `FiveDx.answer()`;
* the seat buttons go to the hub with `FiveDx.button()` (names from the hub's welcome, `a`-`d` by
  default), so the show's `on_input` blocks react to them;
* everything else the plug-in offers - events, reactions, scores, shared values, a seat's own
  motion (`FiveDxSeatMotion`) - is there for a scene of your own: put it into the project, set
  `"extra_scene": "res://my_scene.tscn"` in `config.json`, build. The player adds it under the XR
  origin when it starts; its scripts use `FiveDx` as any game does (the plug-in's README.md).

Without `play_url` nothing connects, and the player only plays the Control Server's programmes.

## Package contents

```
project.godot, export_presets.cfg, icon.svg   Godot project (open this folder in Godot 4.7)
scenes/main.tscn                              main scene (XR origin, camera, controllers)
scripts/app.gd                                wiring: config, XR or screen, server link, cache, playback, hub
scripts/config/app_config.gd                  config.json, command line, modes
scripts/net/                                  5dx/1 protocol, clock sync, server link, downloads
scripts/media/                                media cache, .motion reader
scripts/playback/                             timeline, drift policy, programme state machine
scripts/video/formats.gd                      which backend plays what, dome mapping
scripts/video/builtin_backend.gd              Godot's VideoStreamPlayer (Theora; MP4 with the FFmpeg add-on)
scripts/video/compositor_backend.gd           Android hardware decoder + OpenXR layer (mono MP4)
scripts/video/video_projection.gdshader       flat/180/360 x mono/SBS/OU, fisheye for domes
scripts/xr/xr_setup.gd                        OpenXR start-up, refresh rate, recentring
scripts/play/seat_input.gd                    keys and buttons -> the seat's buttons
scripts/ui/                                   diagnostics panel, question model and panel
addons/fivedx/                         the Editor's interactivity plug-in (unchanged)
tests/                                        GDScript unit tests + fixtures (run_tests.gd)
tools/provision_headset.sh                    set up a headset with adb
tools/check_references.py                     static cross-reference check (no Godot needed)
tools/ci/install_godot.sh                     Godot + templates for the workflow (checksummed)
tools/ci/run.sh                               a workflow step; a failure's output becomes an annotation
dist/                                         start files and START-HERE.txt of the PC builds
.github/workflows/build.yml                   tests and all builds on GitHub
config/config.example.json                    every configuration key with its default
protocol/                                     JSON Schema of the control protocol
README.md INSTALL.md CONFIGURATION.md VIDEO_FORMATS.md PROTOCOL.md TROUBLESHOOTING.md BUILDING.md
THIRD_PARTY.md LICENSE VERSION CHANGELOG.md
```

The FFmpeg add-on (`addons/ffmpeg`) and the OpenXR vendors add-on (`addons/godotopenxrvendors`)
are not in this package: the workflow downloads them (pinned versions, checked by SHA-256), and
BUILDING.md gives the commands for a build on your own computer.

## Verification status of this release

* Every GDScript file passes `gdparse` and `gdlint` (gdtoolkit 4.5.0); `tools/check_references.py`
  finds no call of a missing member; the shell scripts pass `shellcheck`.
* **The player has not been run in Godot, in a headset or on a PC by its author.** The unit tests
  (`tests/`, now also the plug-in's `FiveDx` as the player uses it, the seat buttons, the PC and
  dome format rules) run in the workflow's first job; the PC build's start-up and the FFmpeg add-on
  are checked there too. Run the workflow, then try one headset and one PC before a show.
* The FFmpeg add-on's file list, library search path and FFmpeg build options were read from its
  release; the engine behaviour the player relies on (OpenXR switched on by `--xr-mode on`, native
  libraries copied next to the program) was read from Godot 4.7.2's source.
* BUILDING.md, section 7, lists what was and was not executed.

## Safety

The player does not move anything; the motion platforms are driven by the Editor's motion
controller. Headsets worn on a moving platform add their own risks: disorientation, motion sickness
and objects hidden from view. The theatre's procedures must cover passenger restraint, the
emergency stop, staff supervision and what the Editor's documentation lists. This software has
**no** safety certification.
