# Command reference

```
5dx [FILE]                 the Editor (desktop application); FILE = project (.5dx), video, .motion
                           or a recorded live session (.5dlive)
5dx extract COMMAND ...    video -> .motion
5dx controller COMMAND ... show service and platform tools
5dx fx COMMAND ...         effects files, venue patch, live DMX tools
5dx live COMMAND ...       live mode: motion, effects and bass from a game, a picture or sound
5dx stream COMMAND ...     streaming: videos to any device on the network, on one clock
5dx play COMMAND ...       interactive mode: every seat its own motion, events, scores, questions
5dx version | --version | --help
```

Everything here is in the Editor too, with a form for the options: **Tools ▸ All functions…**
(`Ctrl+Shift+F`, or `Ctrl+K` and a word; USER_GUIDE.md, "All functions"). It shows the command it runs, to be copied from there.

Every part has `--help` (`5dx fx --help`, `5dx fx play --help`, …). The AppImage is the
`5dx` command: `./5Dx-Editor-6.0.0-x86_64.AppImage fx info ride.motion`.

Commands of their own for three parts: `5dx-extract …` = `5dx extract …`, `5dx-motion …` =
`5dx controller …` (also `5dx motion …`), `5dx-server …` = `5dx server …`. The desktop
launcher is installed as `5dx-editor`.

Exit codes of all commands: `0` success · `1` the check failed (validation, patch errors, strict
preflight, nothing received) · `2` error (unreadable file, invalid configuration, missing device);
the message is printed on stderr as `error: …`.

---

## `5dx extract` — motion, vibration and effects from a video

### `info`

```bash
5dx extract info ride360.mp4 [--no-hash]
```

Size, frame rate, duration, the guessed VR layout and the SHA-256 of the file.

### `generate`

```bash
5dx extract generate VIDEO [-o OUTPUT] [--programme-id N] [--projection flat|180|360]
                         [--stereo mono|sbs|ou] [--hfov DEG] [--rate HZ] [--gain G]
                         [--profile PROFILE.toml] [--settings SETTINGS.json] [--report REPORT.json]
                         [--effects none|suggest] [--no-scenes] [--bass] [--fx EFFECTS]
                         [--allow-violations] [-q]
```

| Option | Default | Meaning |
|---|---|---|
| `-o, --output` | `VIDEO` with `.motion` suffix | output file; the location is checked before the analysis starts |
| `--programme-id` | 1 (or settings file) | Control Server programme number; must match the programme |
| `--projection`, `--stereo` | guessed from the aspect ratio | **set them explicitly** to the programme's layout |
| `--hfov` | 75 | horizontal field of view of flat video (degrees) |
| `--rate` | 100 | motion sample rate, 50–200 Hz |
| `--gain` | 1.0 | global cue gain |
| `--profile` | bundled example profile | the platform profile the result must fit (the file the show service uses) |
| `--settings` | defaults | settings JSON (see `settings`); command-line options override it |
| `--report` | — | also write the validation report as JSON |
| `--effects suggest` | `none` | draft the effect tracks: wind, vibration, air blasts and strobe from the camera motion and the sound; rain, fog, heat, bubbles, snow, water and scent from the scenes in the picture and the sound (USER_GUIDE.md, SCENE_DETECTION.md). What was seen and heard is printed |
| `--no-scenes` | off | with `--effects suggest`: do not look for scenes (a little faster; only the first four kinds are drafted). Without the scene models the result is the same and a note says so |
| `--bass` | off | embed the bass of the video's sound track. A video without sound gets none and a note says so; an installation that cannot read sound at all stops with an error before the analysis |
| `--fx FILE` | — | embed this effects file (`.fx.json`, or a `.motion` file to copy its effects from). Its duration must match the video |
| `--allow-violations` | off | export even if validation fails — **testing only** |
| `-q, --quiet` | off | no progress output |

Runs analysis → generation → processing → validation, prints the validation table and exports only
if validation passes. Without `--effects`, `--bass` and `--fx` the result is a motion-only file.
The scenes are looked for only with `--effects suggest`; the motion is the same with and without.

```
5Dx Editor 5.1.0: storm-ride.mp4 -> storm-ride.motion
  3840x1920 30.00 fps 182.40 s, 360/mono, sha256 684571891439e598…
  surge position        84.10 mm  limit   120.00 mm  OK
  …
validation PASSED against profile 'My hexapod'
  scenes: seen rain 41 s, fire 12 s; heard rain 38 s, thunder 9 s (182 pictures looked at)
  classes: vehicle 61%, rapid 22%, handheld 12%, cut 5%; events: 214; impacts: 9
  effects 1.0.0: 182.40 s, 5 track(s)
    wind             Wind                  96 curve point(s), peak 100 %
    vibration        Seat vibration        140 curve point(s), peak 91 %
    air              Air blast             9 cue(s), 2.2 s, peak 100 %
    rain             Rain                  3 cue(s), 41.0 s, peak 95 %
    heat             Heat (fire)           2 cue(s), 12.0 s, peak 100 %
    bass track: 182.40 s mono @ 2000 Hz, low-pass 120 Hz, gain +0.0 dB, 713 KiB PCM
wrote storm-ride.motion (programme 3, 100 Hz, sha256 …) in 331.7 s
```

(The layout of the output; the numbers are an illustration. `5dx fx check storm-ride.motion`
then shows what the default limits make of 41 seconds of rain.)

Manual motion and hand-placed cues are made in the Editor; on the command line a hand-made
`.fx.json` can be embedded with `--fx` or afterwards with `5dx fx embed`.

### `validate`, `settings`, `profiles`

```bash
5dx extract validate programme.motion --profile my-hexapod.toml    # limit check of an existing file
5dx extract settings my-settings.json                              # write all settings with their defaults
5dx extract profiles                                               # list the bundled platform profiles
```

Batch example:

```bash
for v in videos/*.mp4; do
  5dx extract generate "$v" --projection 360 --stereo mono --profile hexapod.toml \
      --effects suggest --bass -o "out/$(basename "${v%.mp4}").motion" -q || echo "FAILED: $v"
done
```

---

## `5dx fx` — effects

### Files

```bash
5dx fx info FILE [--json]                    # tracks, cues, bass track of a .motion or .fx.json
5dx fx extract MOTION [-o OUT.fx.json]       # effects of a .motion file as a standalone file
5dx fx embed MOTION EFFECTS [-o OUT] [--force]   # put effects into a .motion file (in place without -o)
5dx fx strip MOTION [-o OUT]                 # remove the effects: a motion-only file again
```

`embed` and `strip` copy the motion samples bit-exactly; only the header changes. The file's
checksum changes with it, so upload the new file to the Control Server. `embed` refuses effects
whose duration differs from the motion by more than half a second (`--force` overrides).
`strip` of a file that was motion-only before `embed` gives back the original bytes.

### Venue

```bash
5dx fx example-patch [-o patch.toml] [--force] [--esp32]  # the commented example patch (--esp32: through ESP32 boards)
5dx fx check-patch patch.toml [--platforms P1,P2,...]     # validate; print the DMX address table
5dx fx check FILE [--patch patch.toml] [--platforms ...] [--strict]
5dx fx nodes [HOST ...] [--patch patch.toml] [--platforms ...] [--port N] [--seconds S]
```

`check` is the preflight: one complete show run of the programme through the venue's patch on a
simulated clock, with the engine of the show service. It lists per fixture the requested and the
delivered on-time and every place where a limit holds a cue off, effect types without a fixture,
a bass track without `[audio]`, flash rates above the venue's ceiling. `--strict` returns 1 if
anything is limited or unpatched. **Without `--patch`** the programme is checked against the
default limits of each effect type — what the Editor's *Check* does while no venue patch is
loaded.

`nodes` asks ESP32 boards on the effects link what they have and prints one line each: node id,
firmware, a platform, DMX lines, audio outputs, and — with `--patch` — which platform's or the
theatre's devices are wired to it. Give addresses, or a patch with `protocol = "esp32"` to ask the
boards it names. Returns 1 if none answers.

```
ESP32 effects nodes (UDP port 47002):
  192.168.10.101   node 1, firmware 2.0: platform, 1 DMX line(s), audio 2 channel(s) - PLATFORM-01 (line 1: theatre + PLATFORM-01)
  192.168.10.102   no answer - PLATFORM-02 (line 1: PLATFORM-02) - switched off, another address, or firmware without effects: its part is left out
```

`--platforms` (default `PLATFORM-01`) names the platforms whose per-platform fixtures exist; use
the ids and order of the controller configuration.

### Live DMX (no Control Server, no motion)

```bash
5dx fx play FILE --patch patch.toml [--platforms ...] [--start S] [--end S] [--loop]
                     [--every S] [-q] [--output sacn|artnet|enttec-pro|none]
5dx fx fire FIXTURE --patch patch.toml [--platforms ...] [--level 0..1] [--seconds S]
5dx fx blackout --patch patch.toml [--platforms ...]
5dx fx monitor [--protocol sacn|artnet] [-u UNIVERSE ...] [--bind IP] [--port N]
                   [--no-multicast] [--seconds S]
5dx fx devices
```

| Command | Does |
|---|---|
| `play` | plays the effects (and, with `[audio]`, the bass) of a programme to the venue's outputs in real time, all platforms together. One status line per `--every` seconds with the level of each effect type and the fixtures held by a limit. Ctrl+C stops; dark frames are sent on the way out |
| `fire` | switches one fixture on for a moment (at most 30 s); `id@PLATFORM` for a platform fixture. The fixture's limits apply — firing fog twice in a row shows its cool-down |
| `blackout` | sends zero to every universe of the patch |
| `monitor` | prints the DMX that arrives on this PC, on change: `U2 from '5Dx' seq 17:  1=153 2=255`. Returns 1 if nothing arrived |
| `devices` | lists sound outputs (for `[audio] device`) and serial ports (for `[output.enttec] port`) |

`--output` overrides the patch's protocol for this run (`none`: dry run). With an `esp32` patch,
`play`, `fire` and `blackout` go to the boards the patch names (list them in
`[output.esp32.platforms]`: these tools know no motion links); boards that do not answer are left
out.

`5dx fx test-vectors [-o FILE]` writes the test vectors of the ESP32 effects link (the file
`firmware/esp32-actuator-bridge/test/fx_vectors.txt`, which the firmware's host tests read).

### Devices: the fixture library, the boards, "is the venue ready?"

```bash
5dx fx fixtures search [WORD ...] [--category NAME]
5dx fx fixtures show FIXTURE [--mode MODE] [--effect TYPE] [--output N] [--max-rate HZ]
5dx fx fixtures entry FIXTURE --effect TYPE [--mode MODE] [--output N] [--max-rate HZ] [--id ID]
                          [--universe U] [--address A] [--scope theatre|platform]
                          [--patch patch.toml [--platforms ...]]
5dx fx fixtures library [--add FILE.json ...]
5dx fx nodes [HOST ...] [--patch patch.toml] [--find] [--port N] [--seconds S]
5dx fx ready --patch patch.toml [--platforms ...] [--server URL [--user NAME --password-file FILE] [--insecure]]
                 [--programme FILE] [--no-signal-loss] [--strict] [--json] [-q] [-o FILE]
```

| Command | Does |
|---|---|
| `fixtures search` | lists the devices of the fixture library whose maker and name contain every word, or a category; without anything: the categories. Returns 1 if nothing is found |
| `fixtures show` | the modes and channels of a device; with `--effect`, what each channel would get as a device for that effect |
| `fixtures entry` | the device as a `[[fixtures]]` entry: printed (notes go to the error output, so `>>` and `tee -a` take only the entry), or with `--patch` appended to that file - at the first free address of the universe, with a name of its own - if the patch still loads with it. `--output N`: one output of a dimmer or relay pack. `--max-rate`: the venue's assessed flash-rate limit, if it is above 3 |
| `fixtures library` | how many devices the library holds, from when, and where your own fixture files go; `--add` copies one there (Open Fixture Library JSON) |
| `nodes` | asks ESP32 boards what they have: the hosts given, or those of a patch, or with `--find` every board on this network segment (or at the broadcast addresses given). Returns 1 if none answered |
| `ready` | the venue check: patch, DMX output, ESP32 boards (answers, delay, lost answers, counters, signal loss), sound, the Control Server's headsets and platform controllers, a programme. Returns 0 if READY, 1 if not (`--strict`: also on warnings). The password comes from `--password-file` or `FIVEDX_SERVER_PASSWORD` |

[VENUE.md](VENUE.md) explains the library's rules and every line of the report.

---

## `5dx controller` — show service

```bash
5dx controller run -c controller.toml               # the service (INSTALL.md)
5dx controller check-config -c controller.toml      # platforms; with [effects]: the venue's address table
5dx controller check-platform platform.toml         # validate a platform profile: actuators, link, workspace
5dx controller motion-info FILE [--platform P.toml] # summary of a .motion file, including its effects
5dx controller play-local FILE --platform P.toml [--rate HZ] [--realtime]
5dx controller pose --platform P.toml --pose x,y,z,roll,pitch,yaw [--hold S]     # commissioning (moves hardware)
5dx controller geometry --base-radius R --platform-radius R --neutral-length L [...]   # a hexapod
5dx controller geometry --legs 3|2 --base-radius R --neutral-length L [...]            # a seat
5dx controller ik --platform P.toml --pose x,y,z,roll,pitch,yaw
5dx controller esp32-sim [--port 47000] [--platform-id 1] [--stroke-mm 300]
                             [--dmx-ports 0|1|2] [--audio-channels 0|1|2] [--fx-port 47002]
5dx controller esp32-sim --platform P.toml [--port 47000] [--seconds S]   # the board of that profile
5dx controller modbus-sim --platform P.toml [--port 1502] [--bind IP] [--watchdog-ms 300] [--seconds S]
5dx controller udp-sim --platform P.toml [--port 7408] [--bind IP] [--watchdog-ms 300] [--seconds S]
5dx controller test-vectors [-o FILE]
```

`esp32-sim` is a simulated ESP32 board on this PC: the actuator bridge and, with `--dmx-ports` or
`--audio-channels`, an effects node that answers `5dx fx nodes` and receives DMX and sound
like the firmware does (ESP32_EFFECTS_LINK.md §4). With `--platform` it is the board that profile
needs (its number of actuators, outputs or valves, sensors, ready input) with simulated actuators of
the profile's kind; `modbus-sim` and `udp-sim` simulate a Modbus TCP or UDP device from the
profile's `[modbus]` or `[udp]` the same way. Point the profile's `address` at them
(ACTUATORS.md §7).

`check-config` returns 1 when the effects patch cannot be used and says so — the service itself
would still start and run motion only. With an `esp32` patch it prints which board carries which
devices, taking each platform's board from its motion link (PLATFORM_CONFIGURATION.md,
CALIBRATION.md, ESP32_PROTOCOL.md).

`play-local` runs a `.motion` file through the complete motion pipeline with a simulated bridge
and prints tracking error, stroke use and limiter activity. Effects are not involved: use
`5dx fx check` and `5dx fx play` for them.

### Servo arms and one actuator at a time

```bash
5dx controller geometry --rotary --base-radius 0.075 --platform-radius 0.060 --base-pair-angle 35 \
    --platform-pair-angle 20 --horn-length 0.024 --rod-length 0.125 [--servo-travel 180] [--rotation-centre x,y,z]
5dx controller nudge --platform P.toml --actuator N --by AMOUNT [--hold S]     # commissioning (moves hardware)
```

`geometry --rotary` prints `[geometry]` and `[actuators]` of a platform on six RC servos with horns
and rods (SERVO_ARMS.md). `nudge` moves ONE actuator - `AMOUNT` millimetres out (+) or in (−), a
servo arm's horn that many degrees up or down - holds it and brings it back, inside what the profile
lets that actuator use: which one is it, and which way does it go? With a servo profile,
`check-platform`, `ik`, `pose`, `motion-info` and `play-local` speak of horn angles and servo speed.

`nudge` and `pose` can be run one after the other on a board that stays switched on: each resets the
`TIMEOUT` the board holds since the one before ended. They end with exit code 2 and a line saying
why when the board does not answer, reports a fault that stays (`ESTOP_INPUT`, `CONFIG: …`), stops
with a fault on the way, or does not follow the commands.

### A board on a USB cable: ESP32 or Arduino

```bash
5dx controller ports          # this computer's USB (serial) ports, each with the address to use
```

```
/dev/ttyACM0  -  Arduino Uno
    address = "serial:///dev/ttyACM0?board=arduino"
/dev/ttyUSB0  -  USB Serial
    address = "serial:///dev/ttyUSB0?board=esp32"    (if it is an ESP32)
    address = "serial:///dev/ttyUSB0?board=arduino"    (if it is an Arduino)
```

The kind of board is guessed from the USB maker's number only where that is safe (an Arduino's own
USB chip, the CP210x of an ESP32 dev board); a CH340 sits on both kinds. A serial address is
`serial://PORT` with these options:

| Option | Meaning |
|---|---|
| `board=esp32` (the default) | 921600 baud; the first command goes out at once |
| `board=arduino` | 250000 baud; 2 s of silence after the port is opened, while the Arduino restarts and its boot loader runs (the firmware's `-servo` environments for an UNO, Nano, Mega 2560, Leonardo, Micro) |
| `baud=N` | another speed than the board's (the firmware's `FIVEDX_SERIAL_BAUD`) |
| `settle=S` | another silence, 0 to 10 seconds: `settle=0` for a Leonardo or Micro, which does not restart |

Without `board`, as in `serial:///dev/ttyUSB0?baud=921600`, the board is an ESP32. A misspelt
option or board is refused by `check-platform`.

---

## `5dx theatre` — the theatre on this computer

The Control Server and this computer's motion controller - platforms and effects - as two background
processes in one folder (default `~/5Dx/theatre`; `-d FOLDER` or `FIVEDX_THEATRE`), and what the
Editor's Theatre page does, as commands ([CONTROL_SERVER.md](CONTROL_SERVER.md)).

```bash
5dx theatre [-d FOLDER] init [--port N] [--players N] [--platforms-earlier S]
5dx theatre platform --profile P.toml [--id PLATFORM-01] [--usb PORT [--board esp32|arduino] | --address ADDRESS]
                         [--simulate] | --id ID --remove
5dx theatre effects [PATCH.toml | --off | --on | --remove]
5dx theatre up [--no-controller] | down | status | log server|controller
5dx theatre add VIDEO MOTION [--title T] [--projection 360|180|flat] [--stereo mono|sbs|ou] [--no-loop]
5dx theatre remove CODE
5dx theatre play CODE | pause | resume | stop | sync | black on|off
5dx theatre let-in [CODE] [--as NAME]
5dx theatre players [--address ADDRESS] [--count N]
```

`effects venue.toml` makes the venue's patch part of the theatre: `up` then starts its devices too, and `play` runs them
with every film that has effects. `effects --off` darkens all of them at once, also during a show, while film and
platforms go on; `--on` brings them back, and so does the next `up`. Without anything it says what is chosen. A theatre
that is running takes another patch with the next `up`.

`init --platforms-earlier 0.04` lets the platforms start 40 ms before the picture, to make up for their own delay
(0 to 0.2 s). `init` changes what is given and keeps the rest.

`let-in` without a code lists the players that wait to join, with the four digits each one shows; with a code it lets
that player in, under the first free name or the one given with `--as`.

`platform --usb /dev/ttyACM0 --board arduino` says where the platform's board is, in place
of the profile's own address: on that USB port, an Arduino. `--address` takes any address
(`udp://192.168.10.101:47000`).

Exit codes: `0` done (PLAY: accepted - the devices then get ready and start together), `1` refused or
not running, with the server's reason.

## `5dx server` — the Control Server

`5dx server …` (also the command `5dx-server …`): `serve`, `init`, `user`,
`device-key`, `schema`, `check-config`, `backup`, `restore`, with `-c server.toml` before the command
([server/ADMIN_GUIDE.md](server/ADMIN_GUIDE.md)). It needs the extra `server` (part of `studio`).

---

## Environment

| Variable | Effect |
|---|---|
| `QT_QPA_PLATFORM=offscreen` | run the Editor without a display (tests) |
| `FIVEDX_MODELS=DIR` | use the scene models in this folder instead of the bundled ones (SCENE_DETECTION.md §5) |
| `APPIMAGE_EXTRACT_AND_RUN=1` | AppImage: run without FUSE (same as `--appimage-extract-and-run`) |
| `FIVEDX_THEATRE=FOLDER` | the theatre's folder for `5dx theatre` and the Editor's Theatre page (default `~/5Dx/theatre`, or the folder chosen in the preferences); the folder around it is where the Editor's Tools keep your platforms (`platforms/`) and settings |
| `FIVEDX_WINDOW=1` | set by the Editor for what it starts: single keys, and Ctrl+C as the character 3, come through the standard input |
| `FIVEDX_PREFERENCES=FILE` | the Editor's preferences (default `~/.config/5dx/editor.json`, on Windows `%APPDATA%\5Dx\editor.json`) |

---

## `5dx live` — motion, effects and bass from a running game, a live picture or sound

The guide is [LIVE.md](LIVE.md). Exit codes as everywhere: `0` success, `1` a check failed or the
configuration or a file cannot be used, `2` a package or device that the command needs is missing.

### `sources`

```bash
5dx live sources [--json]
```

Every source with the games it is for, its default UDP port, what to switch on in the game and
where its format is published.

### `example-config`, `check`

```bash
5dx live example-config [-o live.toml]
5dx live check (-c live.toml | --source TYPE) [options as for run]
```

`check` says what a configuration means — source, platforms, effects output, directions that are
turned, strength — and whether it can run (exit code 1 with `PROBLEM …` if, for example, a source
needs the game's address and none is given).

### `run`

```bash
5dx live run (-c live.toml | --source TYPE) [--port N] [--host ADDRESS] [--bind ADDRESS] [--file FILE]
                 [--gain G] [--axis NAME=FACTOR]... [--platform PROFILE.toml]... [--simulate] [--patch PATCH.toml]
                 [--hold] [--no-sound] [--record [FILE.5dlive]] [--window | --no-window] [--seconds S]
                 [--status-interval S]
```

| Option | Meaning |
|---|---|
| `-c, --config` | the configuration (LIVE.md §3); every other option adds to it or overrides it |
| `--source`, `--port`, `--host`, `--bind`, `--file` | the source instead of the configuration's `[source]` |
| `--gain` | strength of the motion, 0–2 |
| `--axis NAME=FACTOR` | direction factor (`surge`, `sway`, `heave`, `roll`, `pitch`, `yaw`); `-1` turns it round |
| `--platform` | a platform profile in addition to the configuration's (may be repeated) |
| `--simulate` | simulation driver for every platform: no hardware is addressed |
| `--patch` | the venue's effects patch |
| `--hold` | start held: nothing moves until released (Space) |
| `--no-sound` | without a patch: no shaker sound on this computer |
| `--record [FILE]` | record the session — to FILE, or with a dated name into the configured (`[live] record`) or current folder |
| `--window` / `--no-window` | the live window (default: on for a picture source in delay mode, otherwise the terminal). With the window the show runs in a second process that the window starts (LIVE.md §8); grabbing the screen (`capture = "screen"`) needs the window |
| `--seconds` | end by itself after this long |

Keys in the terminal: Space hold / release, `+` `-` strength, `e` engage after a fault, `r` record
on / off, `q` end. Ending (also with Ctrl+C) fades to rest and brings the platforms to neutral
before the links are closed. The end report says how many samples the source delivered, how many
packets or values were refused, each platform's last phase and how often its limiter had to work.

### `monitor`

```bash
5dx live monitor (-c live.toml | --source TYPE) [--port N] [--host ADDRESS] [--axis NAME=FACTOR]... [--seconds S]
                     [--record [FILE.5dlive]]
```

No platform, no effects: prints what the source delivers in plain words whenever that changes
(`speeding up`, `braking`, `pushed left (left turn)`, `nose turning left`, `lifted` …) with the
numbers behind them. This is the tool for checking a game's directions (LIVE.md §4).

### `sim`

```bash
5dx live sim --format FORMAT [--to HOST[:PORT]] [--rate HZ] [--seconds S]
```

Plays the game's part: sends a made-up 40-second drive (pull away, a left bend, a rough stretch, a
right bend, a crest, rain, a collision, braking), again and again, as packets of `open`, `forza`,
`f1`, `dirt`, `pcars2`, `outsim`, `beamng`, `xplane`, `flightgear` — or waits to be asked like the
real thing for `assetto` (handshake on UDP 9996) and `gt7` (heartbeat on UDP 33739).

### `info`, `convert`, `align`

```bash
5dx live info SESSION.5dlive [--json]
5dx live convert SESSION.5dlive [-o OUT.motion] [--platform PROFILE.toml] [--programme-id N] [--gain G]
                     [--video VIDEO [--offset S] [--projection flat|180|360] [--stereo mono|sbs|ou]]
                     [--kind auto|car|aircraft|ride] [--start S] [--end S] [--no-effects] [--no-bass]
                     [--allow-violations]
5dx live align SESSION.5dlive VIDEO [--seconds S] [--projection …] [--stereo …]
```

`convert` makes a programme of a recorded session (LIVE.md §11): motion with the offline cueing,
fitted to and validated for the platform profile (default: the bundled example), the session's
effects as tracks, the shakers' sound as bass track. Exit code 1 if the validation fails (nothing
is written unless `--allow-violations` — testing only). Needs the workstation packages.

`--video` names the video the programme is for — a recording of the same session. The programme
then has the video's length and reference (the Control Server accepts a motion file only with the
video it names), and `--offset` is the second of the session at which the video begins; without
it that second is found by comparing the picture with the session, and the command stops with an
error rather than guess if the match is poor. `--start` / `--end` cannot be combined with
`--video`. `align` only reports that second (exit code 1: not found).

### `sender`

```bash
5dx live sender godot|unity|python|flightgear [-o FILE_OR_FOLDER]
```

Prints (or writes) a ready sender of the open live format ([LIVE_FORMAT.md](LIVE_FORMAT.md)) for
Godot 4 (`FiveDxLiveSender.gd`), Unity (`FiveDxLiveSender.cs`) or plain Python, or the protocol file
FlightGear needs (`fivedx.xml`).

### `devices`, `calibrate`

```bash
5dx live devices
5dx live calibrate (-c live.toml | --source screen ...) [--seconds S]
```

`devices` lists the sound inputs (for `type = "sound"` and `sound_device`; on PulseAudio / PipeWire
the "Monitor of …" entries carry what the computer plays) and the screens (for `capture = "screen"`).

For a picture source: shows a black / white test pattern in a window and measures how long after
each change the captured picture shows it (LIVE.md §9). The pattern must be inside what the source
captures.

## `5dx stream` — videos to any device on the network, on one clock

[STREAMING.md](STREAMING.md) is the guide. `serve`, `check`, `probe`, `control` and `cert` need
nothing beyond the smallest installation; `prepare` and `test-video` need the workstation packages.

### `serve`

```bash
5dx stream serve VIDEO_OR_FOLDER... [--port 8080] [--bind ADDRESS] [--title TEXT]
                     [--projection flat|180|360] [--stereo mono|sbs|ou]
                     [--play [VIDEO]] [--loop] [--start-lead S] [--key KEY] [--max-viewers N] [--no-library]
                     [--cert FILE --cert-key FILE]
                     [--follow URL --user NAME --password-file FILE] [--quiet]
```

| Option | Meaning |
|---|---|
| `VIDEO_OR_FOLDER` | files, or folders whose videos are offered (a folder's `stream.toml` gives titles, projection, stereo and programme numbers) |
| `--projection`, `--stereo` | what a single file is, if the guess from its name and shape is wrong |
| `--play [VIDEO]`, `--loop` | start the show at once — the first video, or the named one — and play it again and again |
| `--start-lead` | play starts this many seconds in the future, so that every device is ready (default 3) |
| `--key` | the key of the operator's page (or the environment variable `FIVEDX_STREAM_KEY`); without it a new random one at every start |
| `--max-viewers` | more are refused (default 100) |
| `--no-library` | only the show: viewers cannot pick a video for themselves |
| `--cert`, `--cert-key` | https (STREAMING.md §6) |
| `--follow URL`, `--user`, `--password-file` | follow the show of the Control Server at URL with that account (role VIEWER); the password also from `FIVEDX_STREAM_PASSWORD` |

It prints the addresses — for viewers (`/`), for watching alone (`/library`), for the operator
(`/control?key=…`), for any player (`/media/NAME`) — and then a line whenever something happens.
Ctrl+C ends it.

### `check`, `prepare`, `test-video`

```bash
5dx stream check VIDEO_OR_FOLDER... [--viewers N] [--network MBIT] [--projection …] [--stereo …] [--json]
5dx stream prepare SOURCE [-o OUT.mp4] [--transcode [--height H] [--bitrate MBIT]] [--print-ffmpeg] [--force]
5dx stream test-video -o FILE.mp4|FILE.webm [--seconds S] [--size WxH] [--fps N] [--projection flat|360]
                          [--codec h264|vp8|vp9] [--force]
```

`check` reads a video without decoding it: picture size, codecs, length, bitrate, what it is shown
as, whether browsers play it — and what `--viewers` of them ask of a network; with `--network` the
exit code is 1 if that is more than four fifths of it. `prepare` writes an MP4 with its index at
the front, copying picture and sound as they are — or, with `--transcode`, H.264 with AAC sound;
`--print-ffmpeg` prints the `ffmpeg` command that does the same. `test-video` makes a clock with
a bar that crosses the picture once a second and a beep on every second.

### `probe`, `control`, `cert`

```bash
5dx stream probe URL [--viewers 50] [--seconds 20] [--bitrate MBIT] [--flat-out] [--insecure] [--json]
5dx stream control play|load [VIDEO] | pause | resume | seek | stop | loop on|off | status
                       [--position S] [--loop] [--url http://SERVER:8080] [--key KEY] [--insecure] [--json]
5dx stream cert [-o FOLDER] [NAME_OR_ADDRESS...] [--print] [--force]
```

`probe` is that many simulated viewers of one video's address (`…/media/NAME`), each taking it at
the video's pace; exit code 1 if a real player would have stalled (STREAMING.md §2). `control` is
the operator's page as commands (the key also from `FIVEDX_STREAM_KEY`). `cert` makes
`stream.crt` and `stream.key` for this computer's addresses with the `openssl` program (`--print`:
only the command).

---

## `5dx play` — the interactive mode

Every seat its own motion and effects, events, scores, questions - in a game or inside a film.
[PLAY.md](PLAY.md) is the guide, [PLAY_PROTOCOL.md](PLAY_PROTOCOL.md) the messages. Also
`5dx interactive …`.

### `example-config`, `blocks`, `check`

```bash
5dx play example-config [-o play.toml] [--bench] [--force]
5dx play blocks [--settings]
5dx play check -c play.toml [--strict]
```

`example-config` prints a commented show; with `--bench -o FILE` it writes a version for one PC -
two platforms from a profile it puts next to the file - that runs with `run --simulate` as it is.
`blocks` lists the logic blocks (`--settings`: with every setting and its default). `check` says
what a file means, writes the logic out in words and exits with 1 if it cannot run (`--strict`:
also if there are notes).

### `run`

```bash
5dx play run -c play.toml [--port N] [--bind ADDRESS] [--simulate] [--no-outputs] [--hold]
                 [--start] [--seconds S] [--no-sound]
```

The session: the hub with its pages, the seats' platforms and effects. It prints the addresses of
the operator page (with the key), the seat page, the scoreboard and the game. `--simulate` uses
simulated platforms, `--no-outputs` none at all (logic, scores and questions only - the way to run
it beside a film, PLAY.md §9). `--hold` starts held, `--start` starts the session at once,
`--seconds` ends by itself. Keys: `s` start · `p` pause/resume · `x` end · `r` reset · `Space`
hold/release · `e` go on after a fault · `+` `−` strength · `q` quit. Exit code 1 if the file
cannot be used or the port cannot be opened.

### `bots`, `send`, `status`

```bash
5dx play bots -c play.toml [--url ws://HUB:47020/ws] [--game] [--start --key KEY] [--seconds S]
                  [--seed N] [--press-every S]
5dx play send event NAME [--seat A1] [--value X]     | input BUTTON --seat A1
                  | state KEY VALUE | react '{"accel": [0, 0, 2], "seconds": 0.2}' --seat A1
                  | phase start|pause|resume|end|reset --key KEY | hold on|off --key KEY
                  [--url ws://HUB:47020/ws | -c play.toml] [--key KEY] [--operator]
5dx play status --key KEY [--url http://HUB:47020] [--json]
```

`bots` are simulated players, one per seat: they press buttons and answer questions; with `--game`
also a simulated game that sends hits and every seat's telemetry. `send` is one message to a
running session, for scripts and tests (exit code 1 if the hub refuses it). `status` prints what a
session is doing; `--json` gives everything the operator page gets.

### `addon`

```bash
5dx play addon -o MY_GODOT_PROJECT [--force]
```

Writes the Godot 4 add-on into `MY_GODOT_PROJECT/addons/fivedx` (PLAY.md §6). It refuses a
folder without `project.godot` unless `--force` is given.
