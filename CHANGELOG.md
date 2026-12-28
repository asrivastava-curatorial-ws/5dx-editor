# Changelog

All notable changes are documented here. The project uses semantic versioning. Up to 3.6.0 the
program was called Extended 4D Editor; versions before 2.0.0 are those of the two products that
one replaced.

## 6.0.0 - 2026-12-26 — a new window: Edit and Show; a package for Ubuntu

### Changed

- **The window is new.** **Edit** makes a programme, step by step - Start, Video, Motion, Effects, Check, and
  Interactive for the blocks and wires of an interactive show. **Show** runs one: Overview, Theatre, Live,
  Interactive, Stream, Venue, Platforms. What stood in numbered buttons, four tabs and a dozen windows is on these
  pages. Nothing was left out: every menu entry and every field of 5.2.0 has its place (docs/MIGRATION.md, "Where
  things are now"). A page can still stand in a window of its own, on a second screen.
- **Its look**: dark or light, five colours, sizes from 90 to 150 %, also for the live window. The fonts are Inter and
  JetBrains Mono, both inside; the signs are Lucide's.
- **Live** runs a live show on its page: what the game sends, the seat's movement in words, the platform in 3D, all six
  axes, the effects, every platform's state - and hold, strength, record, end. *Demonstration* shows it without a game.
  **Interactive** does the same for an interactive show: the session, every seat, the questions.
- `Ctrl+K` finds anything now; *All functions* is on `Ctrl+Shift+F`.
- The live window reads better from a distance: larger figures, the same colours as the Editor.

### Added

- **Find anything** (`Ctrl+K`): pages, menu entries, all functions of the command line, recent files.
- **Overview**: what runs at this moment and how it stands, with buttons to start and stop it. The rail shows it too: green
  - done, orange - look here, red - outside a limit, or live.
- **Preferences** (`Ctrl+,`): the look, the menu bar, your own folder instead of `~/5Dx`, your platform for every new
  programme. The Start page lists the files used last. All of it is in one small file on this computer.
- An analysis can be **stopped**; everything is then as it was before.
- **Save** is offered before unsaved changes of a programme or a venue patch would be lost (so far: only discard them or
  not). Questions, messages and, on Linux, the file dialog have the window's look; the file dialog begins where the
  last file was, and has your folders and other disks beside the list.
- Files can be **dropped** on the window.
- **What next** after an export: into the theatre, a dry run on a simulated platform, whether it suits another platform.
- **A package for Ubuntu** 24.04 and later, Kubuntu, Linux Mint 22 and Debian 13: `5dx-editor_6.0.0_amd64.deb`. It
  brings its own Python and Qt, a menu entry, a manual page, a double-click for `.5dx`, `.motion` and `.5dlive`, and lets
  whoever sits at the computer use Arduino and ESP32 boards on USB at once. INSTALL.md §1; made by
  `packaging/deb/build-deb.sh`.
- The workflow **Linux build** makes the Ubuntu package and the AppImage on GitHub, tries them and attaches them to the
  release, as *Windows build* does for the installer. Both start with a tag `v…`.
- Windows: the installer also offers `.motion` and `.5dlive` files for a double-click.
- **Film, platform and effects from one button.** The page *Theatre* takes the venue's patch (*Effects ▸* **Choose…**, or *Venue ▸
  More ▸* **Run these devices with every show of the theatre**). **Start the theatre** and **Play** then run fans, fog, light and shakers
  with the film; so far that needed a settings file and a second program. The page says which effects are on at this moment
  and what is wrong with a device. **Effects off** darkens all of them at once, also in the middle of a show, while film and platforms go
  on. It works without a platform too. *More ▸* **Bring the platforms into step…** lets the platforms start up to 200 ms earlier. In a
  terminal: `5dx theatre effects`, `5dx theatre init --platforms-earlier`.
- **Shakers without a text file.** *Venue ▸ Shakers ▸* **Set up…** chooses the sound output that plays the bass and the seat
  vibration, its sides, levels and tone, and how much earlier it plays; **Try it** lets it sound. For the outputs of the ESP32 boards too.
- **A manual with pictures**: `docs/5Dx-Editor-Manual.pdf`, in *Help ▸ User manual*. It begins with ten minutes at the
  screen and goes on to the hardware, a show from start to end, live shows, Godot, 5Dx Player, and every page, button
  and function. Its source is `docs/manual/`; `tools/build_manual.py` makes it.
- **Players join by themselves**: 5Dx Player 6.0 finds the theatre in its network and shows four digits; the page Theatre
  shows the same ones, with **Let it in** (`5dx theatre let-in`). No setup file has to be copied. UDP port 47830.
- **3D films from MP4** are accepted for the theatre: 5Dx Player 6.0 plays them in a headset too.

### Fixed

- **The window could stand still for ever** when a closed dialog or menu was cleared away by Python in the thread of an
  analysis or of the Theatre page's questions to the server. Python now clears away in the thread of the windows only.
- On a small screen the settings of the ESP32 boards on the page *Venue* were squeezed; the column rolls now.
- A function that is stopped in the window ends properly - a platform goes to rest first - also when a script has started
  the Editor in the background (`5dx &`). There it was cut off after 12 seconds.
- The AppImage build no longer stops when upstream has replaced the AppImage runtime: it takes a dated release.
- The AppImage is smaller: of Qt it carries only what the Editor loads.
- *Add a video…* took a flat film for a 360° one when only the shape of its picture told what it is.
- **Go live** on the timeline warns when the theatre already sends to the same devices: two senders make a device flicker.
- **What next ▸ Into the theatre** says that the theatre has to be started first, instead of failing at the server.
- When another platform is chosen, the motion is worked out for it at once; so far the lanes stayed empty until the next
  change of a setting.

### Removed

- `fivedx_extractor.gui`, the 3D view of the earlier window (now `fivedx_studio.gui.views`).

### Not changed

Files, commands and their settings files, the Control Server's protocol, the boards' firmware (2.0.0). Nothing has to be
converted or flashed. 5Dx Player 5.1.0 still works; 6.0.0 comes with this version (`player/CHANGELOG.md`).

### Tested, and what was not

On Linux: the whole test suite, 1002 tests, also with Python 3.12 and exactly the versions inside the packages - among
them a live show and an interactive show that really run on their pages, and every function of the command line run
through its form. Every menu entry and every field of 5.2.0 was looked for in the new window. Every page was looked at,
dark and light, at 100, 125 and 150 %. The package for Ubuntu: installed with apt on Ubuntu 24.04, used with mouse and
keyboard on an X server as an ordinary user, tried without a network, removed. The AppImage's build script: run from
beginning to end, with Ubuntu's Python in the place of the one it downloads (docs/APPIMAGE.md §6). Projects and
motion files of 5.2.0 opened in 6.0.0 and the other way round; the same video gives the same motion in both, bit for bit.
The full show from one button: two simulated headsets, a platform whose board is simulated, wind and fog as real sACN
packets, within 60 ms of their place (`integration/run_theatre_integration.py`); the shakers' sound, recorded at the output of
a sound server without a sound card, is the programme's bass, 31 ms after its place, and 8 ms with *Play earlier by* 30 ms.
The standstill of the window: provoked on purpose, it came within seconds; since the change 14 000 dialogs passed.

Not tried: anything on Windows (the build description was run on Linux; the workflow is the test); the window on a
desktop with a graphics card, or under Wayland; any real board, platform, headset or game; the package on another system
than Ubuntu 24.04.

## 5.2.0 - 2026-12-25 — every function in the Editor's windows, 47 platform examples

### Added

- **Tools ▸ All functions…** (`Ctrl+K`): every function of the command line (93, with all their
  options) has a form in the Editor. What is open is filled in, the same thing as a command stands
  beside it, what it says is shown in colour, several run at once, **Stop** ends them as Ctrl+C does
  (a platform goes to rest first), and the keys of a running show are buttons. The forms are made
  from the command line's own parsers, so a function added there is in the window at once.
  docs/USER_GUIDE.md, "Tools".
- **Tools ▸ Platform examples and test…** (`Ctrl+Shift+P`): the examples in 3D with sliders for the
  pose; a bench that moves one actuator after the other or the whole platform, on a simulated board or
  a real one (USB, network), checks the profile and dry-runs a programme; **Use in the Editor** and
  **Add to the theatre…**, with the chosen board. Your own profiles are kept in `5Dx/platforms`.
- **40 new platform profiles**, 47 in all: servo models on Arduino, a servo shield and ESP32 (micro,
  standard and strong servos, 120 / 180 / 270 degrees, two, three and six of them), cranks, seats,
  benches and racing rigs on two to five electric actuators, hexapods from 100 to 600 mm of stroke,
  hydraulic and pneumatic platforms, plain valves, and simulated ones. docs/PLATFORM_PROFILES.md.
- **Settings files as text** (*Tools ▸ Settings files*): live show, interactive show, venue patch,
  platform profile, analysis, show service and Control Server - with the complete example to begin with
  and beside it, mistakes shown with their line, a check, and what the file is for one click away.
- The functions that only the command line had are in the menus where the work is: the live show from a
  game's telemetry with its choice of game, platform and strength, its monitor and settings; running an
  interactive show, simulated players, messages and the plug-in for a Godot game (also *Interaction ▸
  Run*); accounts, device keys, backup and logs (*Server*, *Control Server ▸ More*); DMX address list,
  arriving DMX, boards, blackout and example patches (*Venue ▸ More*); all settings of the analysis
  (*Programme ▸ All settings…*).
- Every option of every command has an explanation in `--help`.

### Changed

- A running show writes its state over the last one in the window too, not a new line every half second.
- Ctrl+C at any moment ends `5dx` without a list of program lines (code 130).
- *Platform profile…*: an example chosen there is copied to your own folder. An AppImage has a new place at
  every start, so a project that pointed into it lost its platform.
- A setting that is finer than its field on the Programme tab shows is no longer rounded to it.

### Tested, and what was not

On Linux, without a screen: all 93 functions run through their forms, servers, shows, streams and
simulated boards included; every example checked, moved through its own driver against a simulated board
or device or the Arduino firmware compiled for a PC, and given a programme that passed its validation.
Not yet run: the new windows on Windows; any of the new examples on a real platform.

### Firmware

- Firmware: the Arduino firmware drives the servos through a PCA9685 servo shield as well
  (environment `uno-pca9685-servo`, `FIVEDX_PCA9685` in `include/config_arduino.h`): servo 1-6 on
  its channels 0-5, over I2C; a shield that does not answer is reported as the fault OUTPUT.
  docs/SERVO_ARMS.md §3. Tested on a PC with the firmware's own code and a modelled chip
  (`integration/run_arduino_integration.py --pca9685`: 20 of 20); not yet built with the AVR tool
  chain or run on a board.
- Firmware: the ESP32 environments that move a platform did not compile with the ESP32's Arduino core
  2.x, which compiles as C++11 ("body of constexpr function ... not a return-statement"): the checks
  of the pin numbers are written for C++11 now, and the PC tests compile the firmware as C++11 too.
  All 13 ESP32 environments checked with clang against the headers of core 2.0.17; not yet built with
  the ESP32 tool chain or run on a board.
- Firmware: an ESP32's Wi-Fi name, password and address can live in `include/config_local.h`, which
  git leaves out. docs/SERVO_ARMS.md §3.

## 5.1.0 - 2026-12-01 — 5Dx Editor: every name is new, nothing else is

5Dx Editor 5.1.0 is Extended 4D Editor 3.6.0 under new names. What the program does and how it
computes is the same - a project of 3.6.0, converted, exports the same motion samples bit for
bit. Because the names are in the commands, the files and the links, nothing of 3.x is used as
it is: docs/MIGRATION.md says how each thing is brought over.

The number continues after 3.6.0; 4.x was never used. Trial builds numbered 5.0.0 were made
earlier and withdrawn: 5.1.0 is not built on them and contains none of their changes.

### Renamed

* **The program:** 5Dx Editor (window title, documents, AppImage `5Dx-Editor-5.1.0-x86_64.AppImage`,
  source package `5Dx-Editor-5.1.0.zip`, Windows installer and programs `5Dx Editor.exe`, `5dx.exe`).
* **The commands:** `5dx` (was `fourdvr`), `5dx-server`, `5dx-motion`, `5dx-extract`, and
  `5dx-editor` for the window. The aliases `fourdvr-studio` and `fourdvr-extractor-gui` have no
  successor.
* **Inside:** the Python packages `fivedx_studio`, `fivedx_extractor`, `fivedx_fx`, `fivedx_motion`,
  `fivedx_live`, `fivedx_stream`, `fivedx_play`, `fivedx_server` (a Python name may not begin with
  a digit); the distribution `5dx-editor`; environment variables `FIVEDX_…`; the theatre's folder
  `~/5Dx/theatre`; data folders `5dx-editor` / `5Dx Editor`; the services `fivedx-motion`,
  `fivedx-server`, `fivedx-stream` with their users and folders; the server's database
  `fivedx.sqlite3`.
* **Files:** projects `.5dx` (`5dx-project`), live sessions `.5dlive` (`5dx-live-session`),
  `.motion` files call themselves `5dx-motion` and begin with the bytes `5DMOTION`, effects
  documents `5dx-effects`, the platform's coordinate system `5dx-platform-iso8855`.
* **Protocols and links:** the server's protocol `5dx/1`; the motion link's packets begin with
  `5DMC` and `5DMS`, the effects link's with `5DFX`; the open live format's key is `"5dlive"`; the
  FlightGear protocol file is `fivedx.xml` with lines beginning `5DFG1`. Versions and contents are
  those of 3.6.0.
* **Firmware 2.0.0** (was 1.5.0): the settings begin with `FIVEDX_`, the libraries are
  `fivedx_link`, `fivedx_io`, `fivedx_fx`, the namespace is `fivedx`, and a board reports firmware
  2.0. The new number is for the new first bytes of the packets: boards with firmware 1.x and this
  program do not understand each other.
* **Godot add-on:** `addons/fivedx`, autoload `FiveDx`, classes `FiveDxLink` and
  `FiveDxSeatMotion`, settings `fivedx/…`, command-line options `--5dx-url` …; the plug-in is
  called "5Dx".
* **On the network:** the DMX source name (sACN) and the sound output's name are "5Dx"; the
  Control Server's page is titled "5Dx Control Server".

### Removed with the names

* Two modules that only kept earlier import paths alive (`…extractor.gui.app`, the name
  `MainWindow` for the Editor window) and the firmware's alias for a setting's name before 1.3.
* The documents no longer say in which version a thing was added, and no longer describe what
  boards, players and files of earlier versions do: none of them work with 5.1.0.

### Corrected on the way

* The Control Server's guides (docs/server/) described scripts and container files of the package
  the server once was. They now give the commands this package has (`5dx server backup`,
  `restore`, a systemd timer that uses them).
* Messages that suggested `pip install` with the package's name now say to install from the
  package's folder (`pip install ".[studio]"`): the package is not in a public index, and the
  name there could be anyone's.
* docs/APPIMAGE.md listed five of the eight end-to-end tests and an AppImage size of 3.3.0.

### Tests

* The 614 unit tests, the firmware's host tests (link core 1027 checks with each size of CRC
  table, effects 182, inputs and outputs 48, the build variants), the eight end-to-end tests, the
  AppImage build and its content tests were run again under the new names; the test vectors of
  both links and the protocol's schema were generated again.
* The converter of docs/MIGRATION.md was tried on files made by 3.6.0.
* **Not tested, as before:** any board, platform, headset, DMX device or real game; the Windows
  build; the firmware compiled for an ESP32 or with avr-gcc (README.md, "What was tested").

---

Everything below was written for Extended 4D Editor and its predecessors and is kept as it was:
the names in it (`fourdvr`, `.4dvr`, firmware 1.x) are those of that time.

## 3.6.0 - 2026-12-01 — an Arduino in place of the ESP32; the board on a USB cable is chosen, not typed

One addition to 3.5.0; nothing else is changed (docs/FIRST_TEST.md, docs/SERVO_ARMS.md §3,
firmware/esp32-actuator-bridge/README.md).

### An Arduino as the board of a servo platform (new)

* Firmware 1.5.0 has a build for Arduino boards with an ATmega chip: `uno-servo`, `nano-servo`,
  `nano-old-servo`, `mega-servo`, `leonardo-servo`, `micro-servo` (`src/main_arduino.cpp`,
  `include/config_arduino.h`). Six RC servos on pins 2-7 over the USB cable, with the link, the
  watchdog and the park ramp of the ESP32's servo build - and nothing else: no network, no effects,
  no sensors, no other actuators. Nothing changes on an ESP32.
* The link core (`lib/fourdvr_link`) builds for an 8-bit chip: its CRC table takes 64 bytes of
  flash there instead of 1 KB of RAM, and `FDVR_STALE_MS 0` switches the check for old commands
  off (an UNO's or Mega's resonator is too far off for it; the Arduino build does).
* **The address says the board:** `serial://PORT?board=arduino` means 250000 baud and 2 s of
  silence after the port is opened - an UNO, Nano or Mega restarts then, and a Mega's boot loader
  never starts the firmware while bytes keep arriving. `board=esp32` is the default (921600 baud,
  no silence); `baud=` and `settle=` say otherwise. `serial:///dev/ttyUSB0?baud=921600` of 3.5
  means what it meant. The show service and the commissioning commands allow the board that much
  longer for its first answer. A misspelt board or option is refused when the profile is read.
* **The Control Server window:** a platform's *Board* is now a choice - as the profile says; on a
  USB cable, with the port picked from the list of this computer's ports and the kind of board
  (ESP32 or Arduino) beside it; or another address. The list of platforms shows "Arduino on
  /dev/ttyACM0".
* `fourdvr controller ports` lists the USB ports with the address for each;
  `fourdvr theatre platform --usb PORT --board esp32|arduino`.

### Tests

* 614 unit tests (598 in 3.5.0): the address and its options, the silence after opening an
  Arduino's port, the longer wait of the driver, the show service and the commissioning commands,
  the USB port list, the board choice in the window (16) - five of them with the Arduino
  firmware's own source running as a program on the PC.
* `test/host` of the firmware: the link core's 1027 checks with both sizes of CRC table (the CRC
  against a bit-by-bit reference), a board with a fast clock, compile checks of
  `main_arduino.cpp` in 6 variants and 9 that must fail, and `arduino_sim`: the Arduino firmware
  behind a pseudo-terminal that restarts when its port is opened, hangs like a Mega's boot loader
  when it hears a byte too early, and hears nonsense at the wrong speed.
* `integration/run_arduino_integration.py`: `nudge`, `pose` and a show through the Control Server
  on that program (19 checks).
* A test of 3.5.0 that runs in real time (`test_the_first_test_over_the_usb_cable`) failed on a busy
  computer: a board's own STATUS could arrive before the first answer. It now allows for that.
* The Arduino firmware, the link core and the Servo library 1.3.0 pass clang's check for the
  ATmega328P, ATmega2560 and ATmega32U4 (16-bit `int`) against the Arduino AVR core 1.8.6 and
  1.8.8 and avr-libc 2.0.0. **Not compiled with avr-gcc, not linked, not run on a board.**

## 3.5.0 - 2026-12-01 — the Control Server in the Editor; platforms on servo arms

Two additions to 3.4.0; nothing else is changed. Films, `.motion` files, projects, configurations,
the protocols and the look of the Editor are those of 3.4 (docs/CONTROL_SERVER.md,
docs/SERVO_ARMS.md, docs/FIRST_TEST.md).

### The Control Server (new in this package)

* The 4D VR Theatre Control Server 1.0 - videos by code, the master clock, headsets and motion
  controllers, its web page, users, audit log, backup - is now the package `fourdvr_server` of the
  Editor: `fourdvr server …` (= `fourdvr-server …`). Protocol `4D-VR-THEATRE/1` 1.0.0, its API and
  its database are unchanged; VR Player 1.x and the show service connect as before.
* **The Control Server window** (**5 Control Server…**, menu *Server*, `Ctrl+Shift+K`): start and
  stop the server and this computer's motion controller as processes of their own (they outlive
  the Editor), add a video with its `.motion` file under its code, see every headset and platform,
  play / pause / resume / stop / sync / black screens, set up this computer's platforms, write the
  players' setup files. Started from the AppImage, the two processes keep the image's files mounted
  after the Editor has ended.
* `fourdvr theatre …`: the same on the command line (`init`, `platform`, `up`, `down`, `status`,
  `add`, `remove`, `play`, `pause`, `resume`, `stop`, `sync`, `black`, `players`, `log`). A theatre is
  one folder: `theatre.toml`, the two configurations written from it, the server's data, logs.
* New extra `server` (FastAPI, Uvicorn, SQLAlchemy), part of `studio`; the AppImage contains it.
  `deploy/systemd/fourdvr-server.service`, `config/server.example.toml`, the server's guides in
  `docs/server/`.

### Servo arms (new)

* `[actuators] type = "rotary"`: a Stewart platform on six RC servos with horns and rods. Inverse
  and forward kinematics of the horn-and-rod leg; an actuator's position is the servo's travel in
  radians, so the limits, the pose limiter, the actuator guard, the links and the simulation work
  unchanged. Poses at or beyond a toggle point (horn and rod in line) are outside the servos' range
  by construction.
* Profile keys `horn_length`, `rod_length`, `horn_direction_deg`, `reversed`, `servo_travel_deg`,
  `min_angle_deg`, `max_angle_deg`, `trim_deg`, `max_velocity_deg_s`, `max_acceleration_deg_s2`,
  `soft_margin_deg`; example `config/platforms/example-rotary-6dof.toml`.
* `fourdvr controller geometry --rotary` prints `[geometry]` and `[actuators]` from five
  measurements; `check-platform`, `ik`, `pose`, `motion-info` and `play-local` speak of horn angles
  and servo speed. New `fourdvr controller nudge`: move one actuator a little and back (which servo
  is it, which way does it turn?).
* The Editor: the 3D view draws horns and rods (and magnifies a small platform), the validation
  table and the status line give servo travel and speed in degrees.
* Firmware 1.4.0: `FDVR_RC_SERVO` (environments `esp32dev-serial-servo`, `esp32dev-wifi-servo`): a
  50 Hz servo pulse (`FDVR_SERVO_MIN_US`, `FDVR_SERVO_MAX_US`, `FDVR_SERVO_TRAVEL_DEG`) on GPIO 18,
  19, 21, 22, 23, 25; positions in micro-radians; parks at the middle of the travel. The board
  reports that it is a servo build (STATUS capability bit 8); a servo profile on another firmware,
  or the reverse, is a `CONFIG` fault and the platform does not move.

### A board that stays on between programs (fixed)

A first test is one program after the other on a board that stays switched on: `nudge`, `pose`, then
the theatre. Each program counts its commands from 1 again, and the board has parked itself with
`TIMEOUT` when the one before ended. In 3.4.0 the second program was not heard until its command
numbers had passed those of the first, `pose` moved nothing after an earlier program and still
printed "reached", and the show service reported the old `TIMEOUT` as a fault.

* Firmware 1.4.0: a command after a silence longer than the watchdog opens a new session, whatever
  its number.
* The show service, `nudge` and `pose`: go on from the command number of a board with older firmware;
  reset a fault found at start (FAULT_RESET until the board answers without one, at most 0.3 s) and
  report only a fault that stays. `nudge` and `pose` end with an error when the board does not
  follow them. The link's counters have `sequence_resyncs`.
* A serial port is opened for one program: a second one is refused with "in use by another program".
* The simulated board (`fourdvr controller esp32-sim`, the simulation driver) answers as the
  firmware does: a STATUS for an accepted command and every 100 ms, nothing for a refused packet.

### Tests

* 598 unit tests (497 in 3.4.0): servo arms (26), the Control Server's own tests (44, taken over),
  the theatre folder and its two processes (8), the Control Server window (4), a board that stays
  on between programs - also over a serial port (19).
* `integration/run_theatre_integration.py`: the theatre of one computer with a simulated servo
  board over UDP and two simulated headsets, after `nudge` and `pose` on the same board (23 checks).
  The integration tests of 3.4 run against the built-in server.
* Not run on hardware: no ESP32, servo, platform or headset was available.

## 3.4.0 - 2026-11-20 — electric, hydraulic and pneumatic platforms; seats on three or two actuators

The show service drives any kind of actuator through the device that holds it at its position:
an ESP32 board, a PLC or drive with Modbus TCP, or a controller with a UDP format of its own.
Films, `.motion` files, the Editor's work and the Control Server are those of 3.3
(docs/ACTUATORS.md, docs/MIGRATION.md).

### Kinds of actuator and platform (new)

* `[platform] actuator = "electric" | "hydraulic" | "pneumatic"` and `control = "position" |
  "onoff"`; `driver` now names the link: `esp32` (the former `servo_electric`, still read),
  `modbus_tcp`, `udp`, `simulation`.
* Platforms with 2 to 6 actuators: `[geometry] dof` names the axes a platform moves; a seat on three
  actuators moves heave, roll and pitch, on two roll and pitch. The other axes are held at zero and
  counted; the Editor's validation and 3D view, `check-platform` and the reach table follow.
  `fourdvr controller geometry --legs 3|2` prints a seat.
* Cylinders on plain solenoid valves (`control = "onoff"`, `[onoff]`): each valve is switched with
  hysteresis, a dwell time and a rest side.
* Supervision of the following error whenever positions are measured (`[supervision]`, defaults per
  kind): an actuator that does not follow its commands stops and parks the platform.

### Links (new)

* **Modbus TCP**: a client of its own (no new dependency) with a configurable register map —
  set-points or valve coils, command state, heartbeat, enable coil, measured positions, ready and
  fault bits (`[modbus]`). The driver ramps to park itself.
* **UDP**: positions, a pose or valve bits in a datagram layout described in the profile (`[udp]`),
  with or without positions coming back.
* Simulated devices for the bench, with simulated electric, hydraulic or pneumatic actuators or
  valves: `fourdvr controller modbus-sim`, `udp-sim`, `esp32-sim --platform`.

### ESP32 firmware 1.3.0, motion link 1.1

* Outputs: PWM (as before), **0–10 V** on GP8403 boards (servo drives, valve amplifiers,
  servo-pneumatic positioners) or **valve outputs**; **position sensors** (4–20 mA or 0–10 V on
  ADS1115 boards); a **supply / drive-ready input** (pressure switch, power unit, drive); 1 to 6
  actuators (`FDVR_AXES`). New environments `wt32-eth01-analog` and `wt32-eth01-valves`.
* Link 1.1: the controller says how many actuators it drives, the board what it has; new faults
  FEEDBACK and SUPPLY. Boards and controllers of link 1.0 keep working with 1.1.
* New portable core `lib/fourdvr_io` (48 host checks); the link core grew to 663 checks; 22 build
  variants and 14 builds that must fail.

### Changed

* The simulation driver reports measured positions from simulated actuators of the profile's kind,
  on the show service's own clock: a simulated platform is supervised like a real one.
* `fourdvr controller check-platform` shows the actuators, the supervision, the valves and the
  link's register map or datagram layout.

### Tested

* 33 of 33 checks of the new `integration/run_actuator_integration.py` (a hydraulic hexapod on
  Modbus TCP, a pneumatic seat on proportional valves and one on plain valves through ESP32 boards,
  an electric seat on UDP, with the real Control Server 1.0.0); the Modbus client against pymodbus
  as an independent counterpart; the test suite. Not tested: any real drive, valve, PLC or
  cylinder; the firmware on an ESP32; Windows.

## 3.3.0 - 2026-11-18 — the interactive mode: seats that play, score and vote; questions inside a film

What the trade calls "5D", "6D" and "7D" is 4D plus interaction. This version adds it as a mode of
its own, built on the live mode: every seat is somebody. Films, `.motion` files, the show service
and the Control Server are those of 3.2 (docs/PLAY.md, docs/MIGRATION.md).

### Interactive mode (new: `fourdvr play`)

* **Every seat its own motion and effects.** A game sends each seat's telemetry (the open live
  format with a `"seat"` key, over the WebSocket or UDP), and *reactions* push a single seat and
  give it effects for a moment - the seat that was hit, its team, everybody else, or all. A
  reaction is an acceleration that goes through the live mode's cueing and the platform's limits.
* **Shared interaction:** events, scores per seat and per team, shared values everybody sees,
  questions answered by each seat for itself or decided by the majority, results at the end (and
  saved as a file).
* **The hub** (`fourdvr play run`): one program with the session (lobby, countdown, running,
  paused, results), a WebSocket for the game, and its own pages - a **seat page** for phones and
  tablets (score, four buttons, the question, the rider's comfort settings), an **operator page**
  (seats, a test push, ask a question, hold, the platforms' state, a log) and a **scoreboard**.
  No Internet is needed; the pages find the hub again after a restart.
* **Each rider's own settings:** motion full, gentle or off, and effects not wanted. Hold stops
  everything at once. `[play.limits]` caps what a block or a game may ask of a seat.
* `fourdvr play example-config [--bench]`, `blocks`, `check`, `run`, `bots` (simulated players and
  a simulated game), `send`, `status`, `addon`.

### The logic: blocks and wires (new)

* Twenty block types - *when* (an event, a button, a time of the session or of the film, a score,
  a shared value ...), *if* (only for a seat or team, by chance, not too often, every n-th time,
  later, all together) and *do* (points, a push and effects, a shared value, tell the game, ask,
  steer the film, the session) - written as `[[play.blocks]]` in the show's file.
* **The Interaction window** in the Editor (*Live ▸ Interactive show: blocks and wires…*,
  Ctrl+Shift+I) draws them: add blocks, pull wires, change settings, undo and redo, *Tidy*. It
  shows the notes of the check and the logic in words. Saving rewrites only the blocks of the
  file and refuses if anything else would change.
* A wire circle must pass through a block that takes time; one signal runs through 400 blocks at
  most; what is left out is counted and shown.

### Questions inside a film (new)

* The hub follows a film the **unchanged Control Server** plays (`[play.film]`) and asks at times
  of the film; a `film` block pauses, resumes or stops it or starts another programme.
* **Decision points:** when a block pauses the film, the film waits and the session goes on - the
  audience votes, the film resumes or branches to another programme. A pause at the Control Server
  pauses the session as well.
* The Control Server schedules its commands ahead; the hub follows that exactly: a countdown over
  the start lead, no cue twice after a resume, one showing of a film is one session.
* There is no jump to a time within a film: the Control Server has no such command.

### Godot 4 add-on (new, not run in Godot)

* `fourdvr play addon -o MY_GODOT_PROJECT` writes `addons/fourd_theatre`: the autoload `FourD`
  (events, buttons, questions, scores, reactions, the session) and the node `FourDSeatMotion` that
  sends a vehicle's motion for its seat. Checked for syntax with gdtoolkit only.

### Seat buttons on the ESP32 boards (firmware 1.2.0, effects link 1.1)

* Up to eight inputs on the board that drives a seat's effects: debounced, every change reported
  three times, compile-time refusal of pins that are in use (`-D FDVR_INPUT_COUNT=N`; the build
  `wt32-eth01-buttons` is a platform board with two). The firmware's
  host tests grew to 182 checks; boards with link 1.0 keep working.
* During a film the boards belong to the show service: `buttons_to` in its `[effects]` section
  passes their buttons on to the hub.

### Windows build set-up (new, not run on Windows)

* The code no longer assumes Linux where it did (child processes, the terminal, key input, data
  folders), and the source has a PyInstaller description of two programs (`fourdvr.exe`,
  `Extended 4D Editor.exe`), an Inno Setup installer and a GitHub Actions workflow that builds
  and tries them. Nothing of it has run on Windows yet (docs/WINDOWS.md).

### Changed

* The show service's effects status used the computer's clock where it should use the
  platform's: no difference in a running theatre, but one test failed on a computer that had been
  switched on for less than seventeen minutes.
* `fourdvr controller check-config` says where the boards' seat buttons go, if anywhere.

### Tested

* 26 of 26 checks of the new `integration/run_play_integration.py` (a game session, and
  questions inside a film with the real Control Server 1.0.0); 20 of 20 checks of the pages in
  headless Chromium; the test suite. Not tested: any real board, phone, headset, platform or
  game; Godot; Windows (docs/PLAY.md §11).

## 3.2.0 - 2026-11-12 — the venue: patch window, fixture library, devices and DMX with the film, "is it ready?"

What a venue's technician did in a text editor and with a device's manual now has a window and a
library, and one report says whether the venue is ready. Programmes, the timeline, the show
service, the firmware and every file format are those of 3.1; a venue patch gained three optional
keys (docs/VENUE.md, docs/MIGRATION.md).

### Fixture library (new)

* **653 real DMX devices** of 138 makers with their modes and channels, from the Open Fixture
  Library (MIT) as of 11 November 2026, inside the package (230 KB) - no network needed. Fixture
  files of your own, or a newer copy of the whole library, are read from a folder.
* **`fourdvr fx fixtures search | show | entry | library`**: find a device, see what each of its
  channels would get for an effect, and get the `[[fixtures]]` entry - printed, or appended to a
  patch file at the first free address, only if the patch still loads with it.
* What is decided for you: the channel the effect drives and its value range (fog output for fog,
  speed for wind, the dimmer otherwise; the colours of a light without a dimmer), colours and
  shutter of a light, resting values, one output of a dimmer or relay pack, 16-bit channels.
* **A strobe flashes itself only if it can be as slow as the venue's limit** (3 flashes a second
  unless assessed otherwise); else its dimmer is switched by us, and a strobe with unknown rates
  and nothing to switch is refused. `check-patch` now warns about a hand-written strobe whose
  slowest rate is above its limit.
* Not read: pixel matrices and modes of more than 32 channels (765 of the 2 904 modes).

### The venue window in the Editor (new: *Live ▸ Venue…*, Ctrl+Shift+D)

* **The patch, made and changed in a window:** the output (sACN, Art-Net, USB DMX, ESP32 boards),
  the boards - **found on the network** and given to their platforms with a double-click - and
  the devices, generic ones or from the fixture library, with every address checked as it is
  typed. Save writes the file as a person would and makes it the Editor's venue patch.
* **Devices with the film, without hardware:** one tile per device as a generic stand-in for what
  it is used for (a fan turns, fog thickens, a strobe flashes at its rate, drops fall, a heater
  glows), with its level, the values sent and what holds it back.
* **Live DMX monitor:** the 512 channels of a universe, each value as a bar and a number, the
  channels of a device in its effect's colour.
* Both follow the playhead. Without LIVE this is a **simulation**: the same effects service as in
  the theatre, with the same limits, sending to nobody. With LIVE it is what goes to the devices.

### "Is the venue ready?" (new: `fourdvr fx ready`, and a button in the venue window)

* One report: the patch; the DMX output (Art-Net nodes that answer a poll); every ESP32 board -
  does it answer, **how long an answer takes, how many were lost**, has it what the patch expects,
  emergency stop, its error counters - **and that its DMX line goes dark by itself when the
  signal stops**; the sound output; the Control Server's **headsets and platform controllers**;
  what the venue does with a programme. READY or NOT READY, exit code 0 or 1, text or JSON.
* Nothing is switched on. The signal-loss test sends the frame of a venue at rest and is left out
  while a show service or the Editor is sending.
* `fourdvr fx nodes --find` asks every board on the network segment instead of named ones.

### Changed

* The limits check no longer says "no fixture for effect type 'vibration'" and "[audio] is not
  enabled" for a venue that plays bass and seat vibration through its ESP32 boards.
* Venue patch: optional keys `model` and `mode` on a fixture and `name` on a channel. **A show
  service older than 3.2 refuses a patch that has them** - update the show PC with the workstation.

### Fixed

* The program could end with a crash message ("Segmentation fault") after its window had been
  closed and everything was saved. Widgets that were put into a row before the row was put into its
  window stayed with Python as well as with the window, and were destroyed twice at the very end.
  Found with the new windows, whose test runs ended that way two times in six; the Editor's own
  window has had thirteen such widgets since 3.0, though it was never seen to crash. Widgets are
  now handed to their windows, and the windows are destroyed in order when the program ends.

### Tests

* 20 new automated tests (350 in all). The ESP32 end-to-end test (27 checks) now also runs the
  venue check against the firmware's own code: with the show service running it leaves the lines
  alone; with nobody sending, each line is seen to go dark 1.1 s after the frames stop.
* Not tested: any real device with a library entry, any board, any Art-Net node, any theatre's
  network (docs/VENUE.md §5).

## 3.1.0 - 2026-11-12 — live mode and streaming

Motion, effects and bass can now come from something that is happening, not only from a file: the
telemetry of a running game or flight simulator, a captured screen or stream, or sound. And the
same program can offer videos to any device on the network, on one clock. Nothing that existed
changes: programmes, the Editor, the show service, files and configurations are as in 3.0
(docs/MIGRATION.md).

### `fourdvr live` (new)

* **`fourdvr live run`** drives the platforms, the DMX effects and the shakers from a live source,
  on the show PC, without the Control Server. Each platform is the show service's own runtime
  (link supervision, fault handling, limiter, kinematics, actuator guard) following a live pose;
  effects go through the unchanged effects engine with the venue patch and its limits.
* **Sources:** game telemetry in the formats their makers publish — Forza Data Out (Motorsport and
  Horizon), EA SPORTS F1 23 / 24 / 25, Codemasters "extradata 3" (DiRT Rally and others), Project
  CARS 2 / Automobilista 2, Assetto Corsa, Live for Speed OutSim / OutGauge, BeamNG MotionSim,
  X-Plane data output, FlightGear (with a protocol file this program writes) — Gran Turismo 7 as
  an experimental source (its format is community knowledge, not published by its maker); an
  **open format** of our own for any experience, with ready senders for Godot, Unity and Python;
  a **captured picture** (screen, capture card, stream, video file); **sound**; a recorded
  session; a built-in demonstration drive. docs/TELEMETRY_FORMATS.md says for every value where
  it comes from and whether its direction is stated, conventional or assumed.
* **Real-time cueing** with the transfer functions of the offline cueing (tested to give the same
  output), soft saturation, and a per-platform soft range before the limiter.
* **Safety net for an unchecked source:** values that are not numbers are refused, extreme ones
  cut; when the source stalls, pauses or is held, motion and effects fade to rest and come back
  only after the source has been steady again; a platform fault waits for the operator; a source
  can never command a pose or a DMX value directly; a stated strobe is ignored unless the venue
  allows it.
* **Effects from telemetry:** wind from speed, seat vibration from engine and road, an air blast
  at a hit, water spray from puddles, rain and snow from the game's weather, and whatever an
  open-format sender states. **Shaker sound** is made as the show runs (engine tone following the
  revs, road rumble, thumps) and goes to the sound card or the ESP32 audio nodes.
* **A picture as source** uses the extractor's tracking frame by frame. Its delay is handled in
  one of two ways: *delay* — the live window shows the picture a set time late, exactly when the
  motion that belongs to it arrives — or *direct* — the picture is not ours, the fast cues are
  turned down. Masks for HUD and cockpit, rest on menus and black screens, optional live scene
  detection, a test pattern to measure the capture delay (`fourdvr live calibrate`).
* **The live window** (`--window`; Editor: *Live ▸ Live show from a game or a picture…*): the
  delayed picture or, without a picture, traces of what the platform is asked to do; state, axes,
  effect levels, platforms; the operator's keys (hold, strength, delay, engage, record). The show
  itself runs in a second process that the window starts: grabbing and painting cannot delay the
  platforms' commands, and a window that is closed or dies ends the show at rest.
* **`fourdvr live monitor`** prints what a source says in plain words ("braking", "pushed left",
  "nose turning left") for checking a game's directions; `[axes]` turns what is the other way
  round.
* **`fourdvr live sim`** plays a game's part in any telemetry format, to test a venue's network
  and configuration without the game.
* **Recording and programmes:** a session is recorded as a `.4dlive` file; `fourdvr live convert`
  and *File ▸ Open* in the Editor make a `.motion` programme of it with the offline cueing, the
  fit to the platform and the validation, the session's effects as tracks and the shakers' sound
  as bass track. Given a video of the session (`--video`; the Editor asks), the programme is made
  for that video — its length and reference, as the Control Server requires — and where the video
  begins in the session is found from the picture (`fourdvr live align`, or `--offset` by hand).

### `fourdvr stream` (new)

* **`fourdvr stream serve`** offers videos over HTTP to any device on the network (docs/STREAMING.md):
  a page for browsers — flat, 180° and 360° video, mono or stereo, with looking around by
  dragging, by a phone's sensors and, in a headset's browser, in VR (both over https) — and each
  file's address for any player. Files are sent as they are (byte ranges, the operating system's
  sendfile): the computer hardly matters, the network decides how many viewers there can be.
* **One clock:** everybody who has the page open sees the same moment. Play is announced a few
  seconds ahead; each device compares its clock with the server's and steers its player. An
  operator's page (play, cue, pause, jump, loop; who is watching and how far off each device is),
  the same as commands (`fourdvr stream control`), and `--play --loop` for a screen without an
  operator.
* **In step with the theatre:** `--follow` takes the timeline from the Control Server — unchanged,
  with a viewer's account — so a phone or a wall screen shows the programme at the position the
  headsets and platforms are at.
* **Tools:** `check` (what a video is, whether browsers play it, what it asks of a network),
  `prepare` (index to the front without re-encoding, or H.264 for every browser), `test-video`
  (a clock, a sweeping bar and a beep: are two screens in step?), `probe` (simulated viewers: does
  the network carry them?), `cert` (a certificate of one's own for https).
* Needs nothing beyond the smallest installation; a systemd unit is in `deploy/systemd/`. In the
  Editor: *Live ▸ Stream the video to the devices on the network…*.

### Other changes

* The bass outputs (sound card and ESP32 audio nodes) can play a live feed beside or instead of a
  programme's bass track.
* The Editor opens `.4dlive` files and has three new entries in the *Live* menu.
* 133 new automated tests (330 in all) and two more end-to-end tests:
  `integration/run_live_integration.py` (a simulated game over real UDP, two simulated boards,
  real sACN, and the Control Server accepting the programme made of the recorded session) and
  `integration/run_stream_integration.py` (a stream server, fifty simulated viewers, four real
  browsers, and a second stream server following the Control Server's show).

### Not tested

No real game, console, simulator, capture card, camera, stream or sound input was available: the
telemetry decoders are tested against packets built from the published layouts, the picture path
against a rendered camera rotation and a ride video, everything else against simulations. The
directions of each game's values must be checked once with `fourdvr live monitor` (docs/LIVE.md §4).
The Godot and Unity senders were not run inside those engines.

Streaming was tried with simulated viewers and with headless Chromium only: no real phone, tablet,
television or headset, no other browser, no real network. VR mode in a headset's browser and
looking around by a phone's sensors are untested on devices (docs/STREAMING.md §8).

## 3.0.0 - 2026-11-11 — Extended 4D Editor

The program has a new name, looks at what a video shows to draft its effects, is organised around
one timeline for motion, vibration and effects, and can send the effects through the ESP32 boards.
Files, projects, patches, configurations and commands of 2.0 keep working (docs/MIGRATION.md).

### Name

- **Extended 4D Editor** instead of 4D VR Theatre Studio: window, AppImage
  (`Extended-4D-Editor-3.0.0-x86_64.AppImage`), source package, Python distribution
  (`extended-4d-editor`; uninstall `fourdvr-studio` first), desktop launcher (`extended-4d-editor`).
  The commands (`fourdvr …`) and the Python modules keep their names.

### Scenes in the video → effects (new)

- While a video is analysed, one picture a second is scored for rain, fog or smoke, fire, bubbles /
  underwater, snow, splashing water, forest, sea and flowers, and the sound track for rain,
  thunder, fire, explosions, splashing, sea, bubbling and wind — by two neural-network models that
  are inside the AppImage and run on the processor. No network, no service; nothing leaves the
  computer. 180° and 360° video: the forward view is looked at.
- From the scenes, effects are drafted: rain, fog bursts, heat for fire, bubbles, snow, water
  spray, scent (cartridge 1 forest, 2 sea, 3 flowers). Sound alone drafts nothing. Together with
  the existing suggestions (wind, seat vibration, air blasts, strobe) every effect lane that is
  still empty gets a draft.
- Four more built-in effect types with default limits: `rain`, `heat` (warm air or a heat lamp for
  fire scenes), `bubbles`, `snow`. "Fog" is labelled "Fog / smoke". The effects document format is
  unchanged (the type of a track has always been a name).
- What was seen and heard is shown in the Effects tab, printed by `extract generate --effects
  suggest`, and saved with the project. `--no-scenes` / *Look for effect scenes* switches the search
  off; the motion analysis is bit for bit the same with and without it.
- Picture model: CLIP ViT-B/32 (OpenCLIP, LAION-400M), image part, 176 MB; sound model: Zipformer
  audio tagger (icefall / sherpa-onnx, AudioSet), 27 MB. `packaging/models/build_models.py` builds
  both from pinned downloads with checksums, without PyTorch, reading the published weights with a
  reader that accepts numbers only, and checks the result against its own reference
  implementation. docs/SCENE_DETECTION.md says what was measured and what was not.

### The window

- Four numbered buttons: **1 Open…** (video, project or `.motion` file), **2 Analyse video**
  (analysis, motion inside the platform's limits, validation, and the draft of the effects, in one
  go), **3 Check** (motion against the platform's limits, effects against the venue's or the
  default limits), **4 Export .motion…**. A line next to them says what comes next.
- One timeline in three groups — **Motion**, **Vibration and sound**, **Effects** — that fold away
  with a click on their heading (`M`, `E`).
- Motion: an intensity lane and a lane for each of the six axes, always visible. Each axis lane
  shows what the platform does on that axis (to the scale of the axis' travel) and carries what is
  drawn by hand on top.
- Clicking a lane shows its options next to the timeline: what the lane is, the limit that applies
  to it (the venue's, or the default), and what can be set — the amount of automatic motion per
  axis, gestures, the bass track's settings on the sound lane, the parameter of new cues (flash
  rate, scent cartridge), DMX address of a raw channel, *Scale…* for a whole effect lane.
- The motion follows the settings by itself: a changed gain or axis amount is applied half a
  second later (`Ctrl+R` for long programmes). The separate Generate / Process / Validate buttons
  are gone.
- A second analysis keeps every lane that has something on it and drafts only the empty ones.
- The limit check also works without a venue patch (default limits) and runs after every edit;
  red marks under a cue show what a limit will cut.
- Live tab: with an ESP32 patch, a table of the boards — which platform or the theatre each
  serves, its address, what it has, whether it answers.
- *Help ▸ How to make a programme*.

### Effects through ESP32 boards (new, optional)

- Venue patch `protocol = "esp32"`: the show service sends DMX levels and the bass / seat-vibration
  sound to ESP32 boards, which put them on a DMX512 line and an I2S audio output. Every platform's
  board has a DMX line of its own; the theatre's devices are on a named board. The show service
  takes each platform's board from its motion link.
- A link of its own, "4DFX" 1.0 on UDP port 47002, beside the unchanged motion link. Boards say
  what they have; the service sends just that. A board that does not answer, has no DMX line or no
  audio output, or a platform without a board is left out silently and looked for again every
  second — motion and all other boards are not affected. Platform status lists the boards.
- Sound goes out as a numbered 16-bit stream at the board's rate (4 kHz), ahead of time by the
  board's buffer; a platform's board plays that platform's show.
- Firmware 1.1.0 (`firmware/esp32-actuator-bridge`): build variants with actuators, a DMX line
  and an audio output in any combination; an effects-only board needs no platform. The effects
  node is a portable core (`lib/fourdvr_fx`) with host tests, shared test vectors and a PC
  simulator; the line goes dark after a second without data, and dark and silent while the
  board's emergency-stop input is active. **Tested on a PC only: not compiled for or run on an
  ESP32** (docs/ESP32_EFFECTS_LINK.md).
- Tools: `fourdvr fx nodes`, `fourdvr fx example-patch --esp32`, `fourdvr fx test-vectors`,
  `fourdvr controller esp32-sim --dmx-ports N --audio-channels N`; `check-config` and
  `check-patch` print which board carries which devices.
- `integration/run_esp32_integration.py`: Control Server, three platforms, the firmware's own
  code as the boards behind real UDP — DMX equal to the programme, the bass in step, emergency
  stop at a board, a board unplugged and plugged in again, a platform without a board.

### Other changes

- `fourdvr fx check` works without `--patch` (default limits).
- Every command ends quietly when the reader of its output stops early (`… | head -3`,
  `… | grep -q`); before, a "Broken pipe" error line could appear.
- `extract generate`: scenes are looked for only with `--effects suggest`; new `--no-scenes`.
- Suggestions never replace a hand-made second lane of a type, as before; the automatic draft
  after an analysis additionally never touches a lane that has anything on it.
- AppImage: the scene models and ONNX Runtime are inside (453 MiB instead of 259 MiB); it still
  needs no network at any time. ONNX Runtime is held below 1.29, because later Linux builds contain
  a telemetry client; the build refuses such a library and `ORT_DISABLE_TELEMETRY=1` is set as well
  (THIRD_PARTY_LICENSES.md). New build options `WITHOUT_MODELS=1`, `MODELS_DIR`, `MODELS_CACHE`.

### Compatibility

- `.motion` 1.0, effects document 1.0, server protocol, motion link, platform profiles, controller
  configuration and venue patches are unchanged. Projects of 2.0 open in 3.0 and the other way
  round.
- Venue patches that used `bubbles` or `snow` as venue-defined types: these names now have default
  limits for values the patch does not set (docs/MIGRATION.md).
- The motion pipeline is the code of 2.0: the same analysis and settings give the same motion.

## 2.0.0 - 2026-11-11 — 4D VR Theatre Studio

One program and one AppImage instead of Motion Extractor and Motion Controller, and 4D effects.

### One program

- `fourdvr`: the Studio (desktop application) without arguments, `fourdvr extract …`,
  `fourdvr controller …` (the show service), `fourdvr fx …`. `fourdvr-extract`, `fourdvr-motion`
  and `fourdvr-extractor-gui` remain as names for the same things.
- One source package with installation profiles: `pip install .` (show service: NumPy, Pydantic,
  websockets only), `".[show]"` (plus sound-card and USB/serial output), `".[studio]"` (everything).
  The show service does not load the desktop toolkit, video analysis or SciPy (tested).
- One AppImage, `4D-VR-Theatre-Studio-2.0.0-x86_64.AppImage`; symbolic links named
  `fourdvr-motion` / `fourdvr-extract` to it behave as the former commands.
- The duplicated modules of the two products (`motionfile`, `kinematics`, `platform_config`) are
  one implementation now.

### Effects (optional everywhere)

- Effects document `4D-VR-THEATRE-EFFECTS` 1.0 (docs/EFFECTS_FORMAT.md): tracks of cues (with
  level and fades) and level curves for wind, water, air, fog, strobe, scent, seat vibration, raw
  DMX channels and venue-defined types, plus a bass track (low-passed programme sound, mono,
  2 kHz). It is embedded in the `.motion` header (key `effects`), so a programme stays one file
  that the unchanged Control Server 1.0.0 validates and distributes; standalone as `.fx.json`.
- Venue patch (TOML, docs/EFFECTS_GUIDE.md): fixtures per effect type, theatre or per-platform
  scope, DMX addressing, channel roles (level, switch, rate, static), lead times, cartridge
  matching for scent, operator switches and masters per type.
- Safety limits per fixture, enforced after the programme is evaluated: maximum level, longest
  activation, pause after an activation, duty cycle, total per show run, soft start/stop, strobe
  flash-rate ceiling (default 3 per second). Conservative defaults per effect type. Strobes that
  the software flashes keep their ceiling in real time — also across cues, seeks, loops and a
  dragged playhead in the Studio — and lose no flash when a DMX frame is late.
- Outputs: sACN / E1.31 (multicast and unicast, universe discovery, stream termination), Art-Net,
  USB DMX (Enttec DMX USB Pro compatible; re-opened automatically after unplugging), and a
  sound-card output for the bass track and a synthesised seat-vibration tone, locked to the show
  timeline (re-synchronised with a cross-fade beyond 30 ms drift, soft-limited).
- Show service: optional `[effects]` section. Platform fixtures follow their own platform and are
  off unless it is playing; theatre fixtures and the bass follow a reference platform. Everything
  goes dark on pause, stop, fault and shutdown. The effects run in their own thread; a wrong patch,
  an unreachable node, a missing sound card or a damaged effects section is reported in the
  platform status and never affects motion. `check-config` prints the venue's address table;
  `motion-info` lists a file's effects.
- Tools: `fourdvr fx info / extract / embed / strip`, `example-patch`, `check-patch`,
  `check` (preflight: a simulated show run of a programme through a venue's patch — what is
  limited, what has no device), `play`, `fire`, `blackout`, `monitor` (shows arriving sACN /
  Art-Net), `devices`.

### Studio

- The Motion Extractor window became the Studio: GitHub-dark look, JetBrains Mono (bundled, OFL),
  menus, a transport bar and a timeline with reference lanes (motion, sound and bass envelope,
  scene cuts, impacts), manual-motion lanes and effect tracks; an inspector for the selection;
  undo/redo; copy/paste; snapping; projects (`.4dvr`, including the analysis, so a project reopens
  without analysing again).
- Manual motion: an intensity curve (×0 … ×2 of the automatic motion) and curves for the six axes,
  with fourteen ready-made gestures, eased between points and applied before the constraint stage —
  hand-made motion passes the same limits and validation. Optional programmes with hand-made
  motion only.
- Sound track: decoded with PyAV (LFE channel of surround files included) or an `ffmpeg` program;
  waveform and bass envelope on the timeline; bass track built automatically, or from another file.
- Suggested effects from the analysis: wind from forward speed, seat vibration from camera shake
  and bass, air blasts at impacts, strobe where the picture flashes. Water, fog and scent are never
  suggested.
- Live output: the Studio drives the venue's devices through the same engine as the show service
  while playing; hold-at-playhead, per-fixture *Fire*, monitor table, blackout; sound-only preview
  without a patch. Venue check with the limited passages marked on the timeline.
- Existing `.motion` files can be opened to add or edit effects; the motion is copied bit-exactly.
- `fourdvr extract generate` gained `--effects suggest`, `--bass`, `--fx`.

### Unchanged

- Motion: extraction produces bit-identical samples from the same analysis as Motion Extractor
  1.1.0; the show service's motion pipeline is the code of Motion Controller 1.0.1 (identical
  `play-local` result on the test programme; platform poses bit-identical with and without
  effects).
- `.motion` format 1.0, server protocol, ESP32 link protocol and firmware.

### Tested / not tested

- 171 automated tests; end-to-end run through the Control Server 1.0.0 to real sACN packets on a
  network interface with frame-by-frame comparison (`integration/run_effects_integration.py`).
- Not tested: physical DMX nodes and effect devices, a physical USB DMX interface, a physical
  sound card with amplifier and shakers. See README.md.

---

## Motion Controller 1.0.1 - 2026-11-03

- Control loop: every tick samples the motion track at its *scheduled* instant instead of the
  wake-up time (wake-up jitter appeared as velocity/jerk noise and triggered the run-time limiter
  on validated files).
- `fourdvr-motion esp32-sim` ends without a traceback on Ctrl+C / SIGINT.
- Packaging: single-file offline AppImage.

## Motion Controller 1.0.0 - 2026-11-02

- First release: motion controller runtime for up to 20 six-DOF Stewart platforms; shared
  timeline playback of `.motion` files with PCHIP interpolation, smooth blends, hard limits on
  pose and actuators; Stewart inverse kinematics; servo/electric driver over UDP or serial to the
  ESP32 actuator bridge (binary protocol 1.0); simulation driver; ESP32 firmware with host-side
  unit tests. Hydraulic and pneumatic drivers are not implemented.

## Motion Extractor 1.1.0 - 2026-11-03

- Vertical load from the vertical centripetal acceleration (dips, valleys, loops, crests);
  scene cuts only on a severe *and* sudden tracking collapse; NaN-safe classification; short
  handheld stretches inside a ride are treated as ride; impacts must stand out locally;
  `generate -o DIR/FILE` creates and checks the directory before the analysis; offline AppImage.

## Motion Extractor 1.0.0 - 2026-11-02

- First release: offline desktop application and CLI that derive perceptual motion cues from a
  programme video and export `.motion` files; deterministic ego-motion estimation for flat, 180
  and 360 video; classical washout and tilt coordination; platform-profile constraints and
  validation; 3D Stewart platform preview.
