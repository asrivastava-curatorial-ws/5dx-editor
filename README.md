# 5Dx Editor 6.0.0

One program for everything between a programme video and a moving, blowing, raining, rumbling
theatre seat. It comes as a package for Ubuntu (`.deb`), as one file for any Linux (AppImage) and
as an installer for Windows, and works without a network. Its window has two parts: **Edit** makes
a programme, step by step; **Show** runs the theatre, a live show, an interactive show or a stream.

* **Editor** (desktop application): open a video and press **Analyse the video**. The motion of the
  platform on its six axes, the vibration and bass for shakers and subwoofers, and a draft of the
  effects (wind, rain, fog, heat for fire, bubbles, snow, water spray, scent, air blasts, strobe)
  are worked out from the picture and the sound. Everything is then edited on **one timeline**,
  checked against the limits, tried live on the real devices, and exported as **one `.motion`
  file**.
* **Control Server** (the page *Theatre* in the Editor, `5dx theatre …`): the server that
  keeps the theatre's videos under their **codes** (1, 2, 3 …), holds the master clock and tells
  every headset and platform which code to play is part of the Editor. One page starts
  it together with this computer's platforms and the venue's effects, adds a video with its `.motion` file, shows
  the devices and plays a code: film, motion, wind and fog from one button — one computer can be the whole theatre
  ([docs/CONTROL_SERVER.md](docs/CONTROL_SERVER.md)).
* **Show service** (`5dx controller run`): the process that plays that file at show time. It
  drives the platforms — **electric, hydraulic or pneumatic**, a six-actuator hexapod or a seat on
  three or two actuators, proportional or on plain valves, through an ESP32 board, **Modbus TCP**
  or a UDP format of their own ([docs/ACTUATORS.md](docs/ACTUATORS.md)), or a small Stewart
  platform on **six RC servos with horns and rods** (servo arms,
  [docs/SERVO_ARMS.md](docs/SERVO_ARMS.md)), whose board is an ESP32 or, on a USB cable, an
  **Arduino** (UNO, Nano, Mega 2560, Leonardo, Micro; the board and its USB port are chosen on
  the Theatre page) — and, in step with them, the DMX devices and the bass shakers —
  from the PC's own outputs (sACN, Art-Net, USB DMX, sound card) or **through the ESP32 boards**
  (a DMX line and an audio output on each). Hardware that is not there is left out without an
  error; everything else keeps running.
* **Live mode** (the page *Live*, `5dx live run`): no file at all. The telemetry of a running game
  or flight simulator, a captured screen or stream, or just the sound drives the same platforms,
  effects and shakers as it happens — through the same limits. A live session can be recorded and
  made into a programme — together with a video of the session, one the Control Server accepts —
  which is how an experience that is not a video becomes 4D ([docs/LIVE.md](docs/LIVE.md)).
* **Streaming** (the page *Stream*, `5dx stream serve`): the same computer offers videos — flat, 180°,
  360°, mono or stereo — to any device on the network: a page for browsers on phones, tablets,
  computers, televisions and headsets, and an address for any player. Everybody who has the page
  open sees the same moment of the video, started by an operator or **in step with the theatre's
  show** ([docs/STREAMING.md](docs/STREAMING.md)).
* **Venue** (the page *Venue*, `5dx fx fixtures`, `5dx fx ready`): the venue's
  patch is made on a page instead of a text editor; real devices come from a **fixture library**
  (653 devices of the Open Fixture Library, inside the package); the devices and the 512 DMX
  channels are shown **with the film, simulated, without hardware**; and one report answers
  **"is the venue ready?"** - ESP32 boards, delays, lost packets, signal loss, the Control
  Server's headsets and platform controllers ([docs/VENUE.md](docs/VENUE.md)).
* **Interactive mode** (the page *Interactive*, `5dx play run`) - what the
  trade sells as "5D", "6D", "7D": **every seat its own motion and effects** from a game, **seat
  buttons, scores, teams and votes**, and **questions in the headsets, on phones and on a
  scoreboard** - in a game, or **inside a film**, where the film can wait for the audience's vote
  and go on or change to another programme. The rules are **blocks and wires** drawn in the
  Editor; a game talks to it through a **Godot 4 add-on** or any WebSocket
  ([docs/PLAY.md](docs/PLAY.md)).
* **All functions** (*Tools ▸ All functions…* in the Editor, or `5dx extract …`, `5dx fx …`, `5dx controller …`
  in a terminal): every function of the command line has a form in the Editor — checks, dry runs,
  simulated boards, telemetry monitor, accounts, backups — and **47 platform examples**, from six
  micro servos on an Arduino to hydraulic rides, can be tried in 3D, on a simulated board or on a
  real one ([docs/USER_GUIDE.md](docs/USER_GUIDE.md#all-functions),
  [docs/PLATFORM_PROFILES.md](docs/PLATFORM_PROFILES.md#the-examples)).

5Dx Editor is the program that was called *Extended 4D Editor* up to its version 3.6.0. It
does what 3.6.0 did; what changed is every name: the program and its commands, its packages and
settings, its files, the links to the boards and the server's protocol. Nothing of 3.x is
understood as it is - a project, a `.motion` file, a configuration, a board or a player is
brought over once ([docs/MIGRATION.md](docs/MIGRATION.md)). The picture in the headsets, and on
Windows and Linux PCs for screens, domes and PC VR, comes from **5Dx Player 6.0.0**, which is
in the same repository (`player/`) and plays films of your own as well. Linux is where the Editor is built and tested; the Windows build is made
and tried by a workflow on GitHub ([docs/WINDOWS.md](docs/WINDOWS.md)).

![Edit: a programme's effects on the timeline, with the film and the platform](docs/images/editor-effects.png)

![Show: a live show from a game's telemetry](docs/images/show-live.png)

```
                 workstation                                            theatre
┌────────────────────────────────────────────────┐   ┌────────────────────────────────────────────────┐
│ 5Dx Editor                                     │   │ Control Server (inside the Editor)             │
│ video ─► camera motion ─► platform motion      │   │   validates, stores, distributes .motion       │
│       ─► sound ─► bass track, seat vibration   │   │   PLAY / PAUSE / RESUME / STOP on one clock    │
│       ─► scenes in picture and sound           │   └───────────────┬────────────────────────────────┘
│            ─► rain · fog · heat · bubbles ·    │                   │ 5dx/1
│               snow · water · scent             │   ┌───────────────▼────────────────────────────────┐
│ ONE timeline:  MOTION                          │   │ Show service (5dx controller run) on a PC      │
│                VIBRATION AND SOUND             │   │  motion ─► limits ─► kinematics ─► ESP32 board,│
│                                                │   │     Modbus or UDP ─► 2-6 electric, hydraulic   │
│                                                │   │     or pneumatic actuators (loop in the drive) │
│                EFFECTS                         │   │  effects ─► venue patch ─► limits ─► either    │
│ limits: platform profile · venue or default    │   │     the PC: sACN / Art-Net / USB DMX, sound card
│ LIVE: the show's own engine on the real devices│   │     or the ESP32s: DMX line + audio output each│
│                  └─► programme.motion ─────────┼──►│  a device or board that is missing: left out   │
└────────────────────────────────────────────────┘   └────────────────────────────────────────────────┘
```

## What the analysis finds, and from what

| Part of the programme | Found from | On the timeline | At the venue |
|---|---|---|---|
| Motion, six axes (surge, sway, heave, roll, pitch, yaw) | camera motion in the picture (optical flow, classical computer vision) | group **Motion**: intensity lane and one lane per axis | Stewart platform, inside the limits of its profile |
| Bass track | the video's sound, low-pass filtered | lane **Sound · bass** | subwoofers / bass shakers |
| Seat vibration | camera shake and bass energy | level curve | bass shakers (a synthesised rumble) |
| Wind | forward speed of the camera | level curve | fans |
| Air blast | impacts in the motion | short cues | air valves |
| Strobe / lightning | sudden flashes of the picture | cues with a flash rate | strobe, LED flash (rate capped by the venue, 3 per second by default) |
| Rain | scenes: rain seen, the more if also heard | cues as long as it rains | overhead rain nozzles |
| Fog / smoke | scenes: fog, mist or smoke seen | a burst when the scene starts, repeated in long scenes | fog or haze machine |
| Heat | scenes: fire seen | cues as long as the fire | warm air or a heat lamp (never open flame) |
| Bubbles | scenes: bubbles or underwater seen | cues | bubble machine |
| Snow | scenes: falling snow or a snow landscape seen | cues | snow machine |
| Water spray | scenes: splashing water seen (and heard, if there is sound) | short bursts | mist nozzles |
| Scent | scenes: forest, sea or flowers seen | one burst a scene, cartridge 1 / 2 / 3 | scent dispenser |
| DMX channel, any other name | — (added by hand) | level curve or cues | lighting, anything the venue patches under that name |

Scenes are recognised on the workstation by two neural-network models that are inside the packages
(a picture model and a sound model, 203 MB together); nothing is sent anywhere and no network is
needed. What they suggest is a **draft**: on 1 052 sample pictures the picture model found most
rain, fog, fire, snow and underwater scenes and raised one false alarm, but it has not been
measured on films, so look at every lane before a programme goes to an audience
([docs/SCENE_DETECTION.md](docs/SCENE_DETECTION.md)). Whatever a file asks for, the venue's limits
decide how long and how often a device runs.

## Nothing depends on anything else

* A programme without effects is a plain `.motion` file. It plays on a venue with or without
  effect devices.
* A programme *with* effects plays on a venue *without* effect devices as motion only; on a venue
  with some of them, effect types that have no device there are skipped.
* A theatre without a venue patch plays motion only. Tests
  check that the platform poses are bit-identical with and without effects.
* With effects through ESP32 boards, the show service asks every board each second what it has.
  A board that does not answer, has no DMX line or no audio output is left out — no error, no
  delay; a board that is switched on later is found within three seconds.
* The effects run in their own thread. A wrong patch, an unreachable DMX node or board, a missing
  sound card or a damaged effects section is reported in the status and never stops or delays
  motion.

## One file

The programme is one `.motion` file: a JSON header (programme, platform limits used, validation
result, and the optional `effects` section with every effect track) followed by a binary block
(the motion samples; the bass track is inside the header's effects section, compressed). The
Control Server stores and distributes it like any motion file. The show service on the PC plays
it and sends each ESP32 board what it needs at that moment: platform positions on the motion link,
DMX levels and bass sound on the effects link. The boards store no programme and need no update
when a programme changes ([docs/ESP32_EFFECTS_LINK.md](docs/ESP32_EFFECTS_LINK.md)).

## Ways to run the same program

| You want to | Run | Details |
|---|---|---|
| make or edit a programme, or run a show from a window | *5Dx Editor* in the menu, `5dx`, or double-click the AppImage | [docs/USER_GUIDE.md](docs/USER_GUIDE.md) |
| keep the videos by code and play them on every headset, platform and effect device | the page *Theatre*, or `5dx theatre effects venue.toml`, `up`, `add`, `play 1` | [docs/CONTROL_SERVER.md](docs/CONTROL_SERVER.md) |
| try it with one ESP32 and a small Stewart platform | | [docs/FIRST_TEST.md](docs/FIRST_TEST.md) |
| run the show PC | `5dx controller run -c controller.toml` | [INSTALL.md](INSTALL.md), [docs/EFFECTS_GUIDE.md](docs/EFFECTS_GUIDE.md) |
| run the Control Server alone, as a service | `5dx server -c server.toml serve` | [docs/CONTROL_SERVER.md](docs/CONTROL_SERVER.md) §5 |
| drive the theatre from a game, a live picture or sound | the page *Live*, or `5dx live run -c live.toml` | [docs/LIVE.md](docs/LIVE.md) |
| show a video on any device of the network, on one clock | the page *Stream*, or `5dx stream serve FOLDER` | [docs/STREAMING.md](docs/STREAMING.md) |
| run an interactive show: seats that play, score and vote | the page *Interactive*, or `5dx play run -c play.toml` | [docs/PLAY.md](docs/PLAY.md) |
| choose and test a motion platform | the page *Platforms* | [docs/PLATFORM_PROFILES.md](docs/PLATFORM_PROFILES.md) |
| use any function without a terminal | *Tools ▸ All functions…* | [docs/USER_GUIDE.md](docs/USER_GUIDE.md) |
| work in a terminal / scripts | `5dx extract …`, `5dx fx …`, `5dx controller …`, `5dx live …`, `5dx stream …`, `5dx play …`, `5dx theatre …`, `5dx server …` | [docs/CLI.md](docs/CLI.md) |

`5dx-extract`, `5dx-motion` and `5dx-server` are `5dx extract`, `5dx controller` and
`5dx server` as commands of their own.

## Quick start

```bash
# Ubuntu 24.04 and later (Kubuntu, Mint 22, Debian 13 ...): then "5Dx Editor" is in the menu
sudo apt install ./5dx-editor_6.0.0_amd64.deb
5dx                                    # the Editor        5dx --help: the command line

# any other Linux (x86_64): one file, nothing to install; it stands for "5dx" below
chmod +x 5Dx-Editor-6.0.0-x86_64.AppImage && ./5Dx-Editor-6.0.0-x86_64.AppImage

# on the command line: motion, bass and drafted effects in one file
5dx extract generate ride.mp4 --projection 360 --effects suggest --bass -o ride.motion
5dx fx info ride.motion

# live mode, without a game and without hardware: a made-up drive in a window
5dx live run --source demo --window

# a video for every device on the network: it prints the address to open in their browsers
5dx stream serve ride.mp4

# an interactive show on one PC: two simulated seats; it prints the pages to open, then press s
5dx play example-config --bench -o play.toml
5dx play run -c play.toml --simulate
5dx play bots -c play.toml --game      # in a second terminal
```

Windows: `5Dx-Editor-6.0.0-windows-x64-setup.exe` ([docs/WINDOWS.md](docs/WINDOWS.md)).

In the Editor: **Open a video…** → **Analyse the video** → edit on the timeline (click a lane for
its options, double-click it to add a cue or a curve point) → **Check** → **Export .motion…** →
**Add it to the theatre** (start the theatre, add the video, play its code). To try the effects on
the devices: *Effects ▸ Try them on the devices*. `Ctrl+K` finds everything.

From this source package (Python 3.12 or newer): see [INSTALL.md](INSTALL.md).

## Documentation

| File | Content |
|---|---|
| [docs/5Dx-Editor-Manual.pdf](docs/5Dx-Editor-Manual.pdf) | **the manual, with pictures**: the first ten minutes, every page and button, the hardware, live shows, Godot, 5Dx Player, a reference (*Help ▸ User manual* in the Editor; its source: [docs/manual/](docs/manual)) |
| [player/README.md](player/README.md) | 5Dx Player: films in headsets, on screens and in domes, alone or in the theatre; its own documents are beside it |
| [INSTALL.md](INSTALL.md) | workstation and show-PC installation, the packages, service, firmware, updating |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | the window step by step: making a programme, running every kind of show, all functions, preferences |
| [docs/FIRST_TEST.md](docs/FIRST_TEST.md) | a first test with one ESP32 and one small Stewart platform, from flashing to a playing video |
| [docs/CONTROL_SERVER.md](docs/CONTROL_SERVER.md), [docs/server/](docs/server) | the Control Server in the Editor: its page, the theatre's folder, `5dx theatre`; the server's own operator, admin, API and backup guides |
| [docs/SERVO_ARMS.md](docs/SERVO_ARMS.md) | platforms on six RC servos with horns and rods: profile, firmware, first power-on, how it is computed |
| [docs/LIVE.md](docs/LIVE.md) | live mode: sources, checking the directions, the delay of a captured picture, safety, recording a session and making a programme of it |
| [docs/TELEMETRY_FORMATS.md](docs/TELEMETRY_FORMATS.md), [docs/LIVE_FORMAT.md](docs/LIVE_FORMAT.md) | what is read from each game's telemetry and how certain each direction is; the open format for your own experience |
| [docs/STREAMING.md](docs/STREAMING.md) | streaming: what a network carries, which videos browsers play, the one clock, in step with the theatre's show, https and VR in a headset's browser |
| [docs/PLAY.md](docs/PLAY.md), [docs/PLAY_PROTOCOL.md](docs/PLAY_PROTOCOL.md) | the interactive mode: seats, scores, questions, blocks and wires, the game's side (Godot add-on), questions inside a film, safety; the hub's messages |
| [docs/SCENE_DETECTION.md](docs/SCENE_DETECTION.md) | how rain, fog, fire, bubbles, snow and scent scenes are found; what was measured; the models |
| [docs/EFFECTS_GUIDE.md](docs/EFFECTS_GUIDE.md) | the venue side: patch file, outputs (network DMX, USB, ESP32, sound), limits, commissioning, safety |
| [docs/VENUE.md](docs/VENUE.md) | the venue's page (patch, devices and DMX with the film), the fixture library, "is the venue ready?" |
| [docs/ESP32_EFFECTS_LINK.md](docs/ESP32_EFFECTS_LINK.md) | DMX and bass through ESP32 boards: wiring, firmware variants, the link's packets |
| [docs/EFFECTS_FORMAT.md](docs/EFFECTS_FORMAT.md) | the effects document (inside `.motion`, or `.fx.json`) |
| [docs/CLI.md](docs/CLI.md) | every command |
| [docs/APPIMAGE.md](docs/APPIMAGE.md) | building, running and licensing of the single-file AppImage |
| [docs/WINDOWS.md](docs/WINDOWS.md) | the Windows build: how the `.exe` and the installer are made, what is different, what is untested |
| [docs/MIGRATION.md](docs/MIGRATION.md) | coming from Extended 4D Editor 3.x or earlier: what is renamed, converted, installed and flashed again |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | problems and fixes |
| [docs/MOTION_ALGORITHM.md](docs/MOTION_ALGORITHM.md), [docs/PLATFORM_PROFILES.md](docs/PLATFORM_PROFILES.md) | how motion is estimated, cued and constrained; platform profiles |
| [docs/MOTION_FORMAT.md](docs/MOTION_FORMAT.md) | the `.motion` file format 1.0 (with the optional `effects` section) |
| [docs/PLATFORM_CONFIGURATION.md](docs/PLATFORM_CONFIGURATION.md), [docs/STEWART_KINEMATICS.md](docs/STEWART_KINEMATICS.md), [docs/CALIBRATION.md](docs/CALIBRATION.md) | show service: configuration, kinematics, commissioning of the platforms |
| [docs/ESP32_PROTOCOL.md](docs/ESP32_PROTOCOL.md), [docs/PROTOCOL.md](docs/PROTOCOL.md) | actuator-bridge link and server protocol |
| [integration/README.md](integration/README.md) | end-to-end tests on one PC: real sACN, simulated ESP32 boards running the firmware's own code, the live mode with a simulated game, and streaming with real browsers |
| [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) | libraries, the bundled font and the two models |

## Package contents

| Path | Content |
|---|---|
| `src/fivedx_studio/` | the `5dx` command, projects, live output, desktop application (`gui/`) |
| `src/fivedx_extractor/` | video analysis, motion cueing and constraints, manual motion, sound track, scene detection, effect suggestions |
| `src/fivedx_fx/` | effects: document format, venue patch, limits, engine, outputs (sACN, Art-Net, USB DMX, ESP32 link, sound), tools |
| `src/fivedx_motion/` | show service: timeline, limits, kinematics, ESP32 motion link, server protocol |
| `src/fivedx_live/` | live mode: sources (telemetry formats, picture, sound), real-time cueing, safety, live effects and shaker sound, sessions, the live window, a simulator of every format |
| `src/fivedx_stream/` | streaming: the video list, the HTTP server with its one clock, the viewer's and the operator's page (`web/`), following the Control Server, tools (check, prepare, test video, simulated viewers) |
| `src/fivedx_play/` | interactive mode: the hub (seats, scores, questions), the logic blocks, the per-seat engine, the server with its pages (`web/`), the film link, the Godot 4 add-on (`godot/`), bots |
| `config/` | example controller configuration, platform profiles, example venue patches (network DMX, ESP32), example live configurations |
| `firmware/esp32-actuator-bridge/` | ESP32 firmware: actuator bridge, DMX output, audio output, seat buttons (any combination), with host tests and a PC simulator; and the Arduino firmware for six RC servos |
| `packaging/models/` | build script for the scene models (pinned downloads with checksums) |
| `packaging/deb/`, `packaging/appimage/` | build scripts of the package for Ubuntu and of the AppImage; `packaging/smoke-test.sh` tries what they have built; `.github/workflows/linux-build.yml` builds both on GitHub |
| `packaging/windows/`, `.github/workflows/windows-build.yml` | the Windows build: PyInstaller description, installer script, the workflow that builds and tries them |
| `.github/workflows/player-build.yml`, `.gitignore`, `.gitattributes` | for the project's repository, which holds 5Dx Player in `player/`: the workflow that builds the player there, and what the repository leaves out and keeps the same on every computer |
| `deploy/systemd/` | service units: the show service, the stream server, the Control Server |
| `docs/manual/`, `tools/build_manual.py` | the source of the manual, and what makes the PDF of it |
| `integration/` | end-to-end test scripts |
| `tests/` | 1002 automated tests (pytest), including the desktop application off-screen |

## What was tested, and what was not

Tested here (see `integration/` and `tests/`):

* **the theatre on one computer**: `5dx theatre up` starts the built-in Control Server and
  the motion controller; a simulated ESP32 of a platform on servo arms is reached over UDP, two
  simulated headsets connect with their setup files; two programmes made with `5dx extract
  generate` are added under codes 1 and 2 and played, paused, resumed, changed and stopped - the
  headsets within 40 ms of the server's clock, the servos inside their range, a board that is not a
  servo build refused. From the same start the venue's wind and fog go out as real sACN packets, within 60 ms of their
  place in the film, and *off* darkens them during the show (`integration/run_theatre_integration.py`, 29 checks). The shakers' sound, recorded at
  the output of a sound server without a sound card, is the programme's bass, 31 ms after its place. The Theatre page
  does the same off-screen (`tests/server/test_server_window.py`);
* **an Arduino in place of the ESP32**: the Arduino firmware's own source, built as a program
  for the PC behind a pseudo-terminal that behaves as the boards do when their port is opened (a
  restart; a Mega's boot loader that a byte disturbs; nonsense at the wrong speed), is driven with
  `nudge`, `pose` and a show through the Control Server: each servo's pulse is the one its angle
  asks for, nothing is lost on the link, and without `board=arduino` there is no answer
  (`integration/run_arduino_integration.py`, `tests/controller/test_arduino.py`);
* the complete chain from an Editor export through the Control Server to the show
  service and **real sACN packets** on a network interface, compared frame by frame with the
  programme (every fixture within 50 ms, pause, resume, stop, a motion-only programme);
* the same chain with effects **through ESP32 boards**, where each board is the firmware's own
  portable code running behind a real UDP socket on the PC: DMX on two boards equal to the
  programme, the bass in step with the show (sample-exact against the programme, played 25 ms
  early for the output stage as designed), emergency stop at a board, a board unplugged and
  plugged in again, a platform whose board never answers;
* scene detection: the picture model against a reference implementation and on 1 052 sample
  pictures, the sound model against its reference implementation; the complete analysis on a
  360° ride video and on a test film cut from still pictures;
* the desktop application off-screen: every page, the one-step analysis, every lane's options,
  the effects on a simulated board while editing, a live show and an interactive show really run on
  their pages, and every function of the command line run through its form;
* the package for Ubuntu: built, installed with apt on Ubuntu 24.04, started, tried without a
  network (`packaging/smoke-test.sh`) and removed again;
* live mode: every telemetry decoder against packets built from the published layouts; a simulated
  game (F1 25 packets over real UDP) driving two simulated boards and real sACN, with the game
  closed and coming back; a rendered camera rotation and a ride video through the picture path;
  the live window on an X server (Xvfb) grabbing a panning picture from the screen while the show
  runs in its own process; recording, the programme made of the session, a video of the session
  found in it by its picture, and that programme accepted and published by the Control Server
  ([docs/LIVE.md](docs/LIVE.md) §13);
* streaming: a server process with fifty simulated viewers at once; four browsers (headless
  Chromium) that start together and stay within a frame of the server's timeline, through pause,
  jumps, a looped 360° video and a late viewer; a second stream server following the show of the
  real Control Server, its browsers at the theatre's position ([docs/STREAMING.md](docs/STREAMING.md) §8);
* the interactive mode: a game session as separate programs over real sockets - two simulated
  platforms, effects and **seat buttons through boards that are the firmware's own code on the
  PC**, seat telemetry, simulated players and a simulated game; **questions inside a film** with
  the real Control Server - a decision point where the film waits and goes on, a vote that starts
  another programme, a seat button that reaches the hub through the show service; and the pages
  for phones, operator and scoreboard in a browser (headless Chromium), with the hub restarted in
  between ([docs/PLAY.md](docs/PLAY.md) §11).

**Not tested: any physical device — and any real game.**

* The interactive mode was **not run with a real game, phone, headset, board or platform**. The
  **Godot add-on and 5Dx Player's question panel were never run in Godot**: Godot was not
  available; they were checked for syntax and references only.
* The **Windows build and the AppImage are made on GitHub**; the author started neither
  ([docs/WINDOWS.md](docs/WINDOWS.md), [docs/APPIMAGE.md](docs/APPIMAGE.md) §6). The **package for Ubuntu** was
  installed on Ubuntu 24.04 only: everything it needs exists under the same names in Ubuntu 25.04, 25.10 and 26.04,
  but it was not tried there, nor on Linux Mint or Debian.

* Live mode was **not run against a real game, console, simulator, capture card, sound input or
  real desktop**: none exists in the test environment. Most games do not publish which way a positive value
  points, so the directions are checked once per game with `5dx live monitor`
  ([docs/LIVE.md](docs/LIVE.md) §4) — with nobody on the platform.
* Streaming was **not tried on a real phone, tablet, television or headset, in no browser but
  Chromium, and on no real network**: VR mode in a headset's browser and looking around by turning
  a phone are untested on devices, and whether a venue's Wi-Fi carries its viewers is measured
  there, with `5dx stream probe` ([docs/STREAMING.md](docs/STREAMING.md) §2, §8).

* **Servo arms were never run on hardware**: no ESP32, RC servo or platform was available. The
  kinematics are tested against the rods' lengths and by simulation; the firmware's servo pulse
  (50 Hz, 500–2500 µs) and pins are what its settings say. Try each servo with `5dx controller
  nudge` before the rods are on ([docs/SERVO_ARMS.md](docs/SERVO_ARMS.md) §4, [docs/FIRST_TEST.md](docs/FIRST_TEST.md)).
* **No headset was connected to the theatre on the Theatre page**: the player's side of the
  protocol is exercised by simulated headsets only.
* The ESP32 firmware was **never compiled for an ESP32 and never run on a board** in this
  environment (the tool chain could not be used here). Its logic is tested on a PC, and the
  board-specific part is checked against the function declarations of ESP-IDF 4.4.7 and 5.1.4,
  but pins, timing of the DMX signal and the audio output must be proven on your hardware:
  docs/ESP32_EFFECTS_LINK.md has the first-power-on checklist.
* The **Arduino firmware was never compiled with avr-gcc, linked or run on an Arduino**. Its
  source passes a compiler's check for the ATmega328P, ATmega2560 and ATmega32U4 against the
  Arduino core's and the Servo library's own files, and runs on a PC as a program; its size on the
  chip and the steadiness of its servo pulses are for the first upload to show
  (firmware/esp32-actuator-bridge/README.md).
* **No device was driven with an entry from the fixture library.** That a device does what its
  library file says is the file's claim; the venue check was run against simulated boards and
  the firmware's code on a PC, not against a board, an Art-Net node or a theatre's network
  ([docs/VENUE.md](docs/VENUE.md) §5).
* No DMX device, fog or snow machine, valve, heater, strobe, scent unit, RS-485 driver, sound card,
  audio converter, amplifier or bass shaker was connected. The USB DMX output (Enttec DMX USB Pro
  compatible) is implemented from the published protocol and verified at byte level only.
* Scene detection was not measured on a set of real films with known content. Treat its
  suggestions as a first draft.

Commission every device with `5dx fx fire` or on the Editor's Effects page as described in
docs/EFFECTS_GUIDE.md before it is used with an audience.

## SAFETY — read before connecting anything

This software generates motion commands and effect triggers. **It is not a safety system and is
not certified for human safety.**

**Motion.** A passed validation means "inside the configured software limits", not "safe for
passengers". The show service enforces each platform's limits again at run time, whatever a file
contains. Structural design, actuator ratings, mechanical end stops, electrical protection, a
hardwired fail-safe emergency stop that removes actuator power independently of this software,
safe behaviour on actuator or power failure, passenger restraint, load testing, commissioning and
validation by qualified engineers against the rules that apply where the theatre operates are the
responsibility of the platform's builder and operator, and outside the scope of this software.
Never ride a platform during commissioning; test with ballast first.

**Effects.** DMX, the ESP32 effects link and audio are entertainment controls, **not safety
functions**. The limits (longest time on, pause after it, share of time, total per show, flash
rate) are numerical safeguards against programming and software errors; they do not make a device
safe. The default numbers are cautious starting values chosen for this software, not figures taken
from a standard: each venue sets its own in its patch after its own risk assessment.

* Power to water, rain, fog, snow, bubble, heat, scent, strobe and air devices that must stop in
  an emergency has to be switched by the emergency-stop circuit, not by DMX. A DMX device that
  loses its signal must switch itself off (set its "hold last value" option to off). An ESP32
  board stops its DMX line and its sound when its emergency-stop input is active and one second
  after the PC falls silent — a convenience, not the safety function.
* **Strobe**: flashing light can trigger seizures in people with photosensitive epilepsy. The
  default ceiling is 3 flashes per second; do not raise it without a documented assessment, warn
  visitors at the entrance, and keep all strobes of a room in step (the software does that for
  fixtures it flashes itself).
* **Heat**: use warm air or a heat lamp at a distance at which skin cannot be burnt, with the
  device's own thermal cut-out; no open flame, nothing that can ignite fog fluid, clothing or
  the seat. The "heat" effect is a comfort effect for fire scenes, not pyrotechnics.
* **Water, rain** near electrical equipment and on floors that become slippery; hygiene of
  standing water (Legionella). **Fog** and smoke detectors, people with asthma. **Snow and bubble
  fluid** on floors, in eyes, on optics of the headsets. **Scent** and allergies. **Wind** and
  loose objects, long hair, eyes. **Bass shakers** and hearing, the pacemaker advice of the
  manufacturer. All of these need the venue's own risk assessment.
* Try every effect with staff before the public, and give operators a way to switch each effect
  type off (`[types.<name>] enabled = false` in the patch) without stopping the show.
* **Live mode** moves people with something nobody checked beforehand: a game, a stream, somebody
  else's program. The software's answer is that such a source can only *describe* what happens to
  a vehicle — the cueing, the platform's limiter and the venue's limits decide what the seat and
  the devices do, and the show fades to rest when the source stalls, pauses or sends nonsense
  ([docs/LIVE.md](docs/LIVE.md) §7). That bounds what can go wrong; it does not replace the
  emergency stop, an operator who watches, a low gain to begin with, or the check of the
  directions with nobody on the platform. A rider who steers the game can provoke the strongest
  motion the gain allows, again and again: set the gain for that.
* **Interactive mode** adds people who push buttons. A reaction is an acceleration for a moment
  that goes through the same cueing and limits; `[play.limits]` caps what a block or a game may
  ask for, seats move only while a session runs and is not held, and every rider can turn the
  motion down or off and refuse single effects ([docs/PLAY.md](docs/PLAY.md) §10). A crowd that
  finds the button that shakes the seat will press it all the time: give such blocks a `cooldown`.

## Versions

| Item | Version |
|---|---|
| 5Dx Editor | 6.0.0 |
| Control Server | inside the Editor, with the Editor's version (`5dx server`, `5dx theatre`) |
| `.motion` format | `5dx-motion` 1.0 (effects are an optional header section) |
| Effects document | `5dx-effects` 1.0 |
| Server protocol | `5dx/1` 1.0.0 |
| Fixture library | Open Fixture Library as of 2026-11-11 (commit 65ca2a42), 653 devices |
| Project file (`.5dx`) | `5dx-project` 1 |
| Motion link to the boards / firmware | 1.1 (packets `5DMC`, `5DMS`; UDP port 47000 or USB serial) / 2.0.0 for ESP32 and Arduino boards. Every board is flashed with this firmware: boards with the firmware of Extended 4D Editor are not understood |
| ESP32 effects link ("5DFX") | 1.1 (UDP port 47002) |
| Interactive hub ("5DPLAY") | 1 (TCP and UDP port 47020) |
| Live session file (`.5dlive`) | `5dx-live-session` 1 |
| Open live format ("5DLIVE") | 1 (UDP port 47010) |
| Stream server | HTTP, TCP port 8080 by default |
| Players that look for the theatre | UDP port 47830 (`finder_port` under `[devices]` in `server.toml`) |
| Scene models | format 1: CLIP ViT-B/32 (LAION-400M) picture model, zipformer audio tagger |
| Works with | 5Dx Player 6.0.0, or 5.1.0 without joining by itself and without 3D MP4 (in the project's repository: the folder `player/`, releases `player-v…`) |

## Licence

MIT — see [LICENSE](LICENSE). Third-party components and the two models:
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Where artificial intelligence is and is not: the motion of the platform comes from classical,
deterministic computer vision and signal processing. Scene detection uses two published
neural-network models that run on the workstation's processor; the program uses no online
service, no language model and no Internet connection, and no video, picture or sound leaves the
computer. The software itself was written with an AI coding assistant.
