# Reference

Every menu, key, function and file, to look things up.

## The menus

They are behind the three lines at the top right, or always in sight with `Ctrl+M`. In *Show ▸ Theatre*, *Live* and the other places the same things are buttons.

<div class="menus">

### File

| Entry | Key | |
|---|---|---|
| New | `Ctrl+N` | An empty project |
| Open… | `Ctrl+O` | A film, project, motion file or recorded session |
| Attach video for preview… | | A film beside a finished motion file |
| Save project, Save project as… | `Ctrl+S` `Ctrl+Shift+S` | |
| Import effects (.fx.json / .motion)… | | Effects of another programme |
| Export effects (.fx.json)… | | The effects alone |
| Export .motion… | `Ctrl+E` | The programme |
| What is in a file? | | A video, a motion file, its effects, a recorded session |
| Make a motion file from a video in one go… | | Without the timeline |
| Quit | `Ctrl+Q` | |

### Edit

| Entry | Key | |
|---|---|---|
| Undo, Redo | `Ctrl+Z` `Ctrl+Shift+Z` | |
| Cut, Copy, Paste at playhead | `Ctrl+X` `Ctrl+C` `Ctrl+V` | Cues and points |
| Duplicate, Delete, Select all | `Ctrl+D` `Del` `Ctrl+A` | |

### Motion

| Entry | Key | |
|---|---|---|
| Automatic motion from the video | | Off: only what is drawn by hand |
| Insert gesture at playhead | | The fourteen ready-made movements ([chapter 4](04-motion.md#draw-by-hand)) |
| Remove all manual motion | | |
| Update the motion now | `Ctrl+R` | |
| Analyse the video again without drafting effects | | |
| All settings of the analysis… | | As text |
| Platform examples and test… | `Ctrl+Shift+P` | |
| Check a motion file against a platform… | | |
| Dry run: a motion file on a simulated platform… | | |

### Effects

| Entry | Key | |
|---|---|---|
| Add effect | | The eleven kinds, a DMX channel, or another kind by name |
| Suggest effects from the video again | | A new draft |
| Look for rain, fog, fire, bubbles, snow and scent scenes when analysing | | On or off |
| Bass track from another audio file… | | |
| Check the effects against the venue's limits | | |
| Effects in files | | Check, play, put in, copy out, remove |

### Live

| Entry | Key | |
|---|---|---|
| Venue: patch, devices and DMX… | `Ctrl+Shift+D` | [Chapter 13](13-venue.md) |
| Is the venue ready?… | | |
| Load venue patch…, Use the sound-only preview (no patch) | | |
| Go live, Blackout | `Ctrl+L` `Ctrl+B` | The effects of the timeline on the real devices |
| Effects and DMX: all functions | | |
| Live show from a game or a picture… | | The *Live* page, [chapter 10](10-live.md) |
| Live show: demonstration drive; demonstration drive in a window of its own | | Without a game |
| Live show: choose the game, the platform, the strength… | | The form of the show |
| Live show: watch what the game sends…, its settings… | | |
| Interactive show: blocks and wires… | `Ctrl+Shift+I` | [Chapter 8](08-blocks.md) |
| Interactive show: run it… | | [Chapter 11](11-interactive.md) |
| Interactive show: plug-in for a Godot game…, its settings… | | [Chapter 24](24-godot.md) |
| Stream the video to the devices on the network… | | [Chapter 12](12-stream.md) |
| Live show, Interactive show, Streaming: all functions | | |

### Server

| Entry | Key | |
|---|---|---|
| Control Server: videos by code, devices, the show… | `Ctrl+Shift+K` | The *Theatre* page |
| Add the exported programme to the Control Server… | | |
| Accounts | | List, add, new password, change the role, lock, unlock |
| Keys for devices…, Back up…, Restore a backup…, Read a log… | | [Chapter 9](09-theatre.md#accounts-keys-backup) |
| Theatre and Control Server: all functions | | |

### View

| Entry | Key | |
|---|---|---|
| Edit: make a programme, Show: run one | `Ctrl+1` `Ctrl+2` | |
| Play / pause, To the beginning | `Space` `Home` | |
| Zoom in, Zoom out, Whole programme | `Ctrl++` `Ctrl+−` `Ctrl+0` | |
| Timeline or curves of the motion | `C` | |
| Fold / unfold the motion lanes, Fold / unfold the effect lanes | `M` `E` | |
| Snap | `S` | |
| Menu bar | `Ctrl+M` | |
| Preferences… | `Ctrl+,` | |

### Tools

| Entry | Key | |
|---|---|---|
| Find anything… | `Ctrl+K` | |
| All functions… | `Ctrl+Shift+F` | [Chapter 15](15-functions.md) |
| Platform examples and test… | `Ctrl+Shift+P` | |
| Settings files | | The seven kinds ([chapter 15](15-functions.md#settings-files)) |
| Motion platform, Motion from video, Effects and DMX, Live show, Interactive show, Streaming, Theatre on this computer, Control Server | | All functions by subject, as below |

### Help

| Entry | Key | |
|---|---|---|
| How to make a programme | | The short guide in the program |
| User manual (PDF) | | This document |
| Keys and mouse on the timeline | `F1` | |
| About | | The version, the licences |

</div>

## More keys

| Where | Keys |
|---|---|
| Timeline | [Chapter 6](06-timeline.md#with-the-keys) |
| A form, a check | `Ctrl+Enter` runs it |
| Lists of functions, settings files | `Ctrl+F` goes to the search |
| Blocks | `Ctrl+Z` `Ctrl+Shift+Z` undo and redo, `Del` removes, `Ctrl+0` shows all, `Ctrl+S` saves |
| A live show | `Space` hold and go on, `+` `−` strength, `R` record |
| An interactive show | `S` start, `P` pause, `X` end, `R` reset, `Space` hold, `+` `−` strength |

## All functions and their commands

Each has a form in the Editor (`Ctrl+Shift+F`) and is a command in a terminal. `--help` behind a command lists its settings: `5dx fx check --help`.

<div class="ref">

### Motion platform

| Function | Command | |
|---|---|---|
| Check a platform profile | `5dx controller check-platform` | Is the profile complete and sensible, and how far does the platform reach |
| Work out the geometry from your measurements | `5dx controller geometry` | Five measurements in, the blocks for the profile out. For hexapods, servo arms and seats |
| Actuator positions for a pose | `5dx controller ik` | How far each actuator goes out for one pose |
| Move one actuator a little | `5dx controller nudge` | One actuator, a few millimetres or degrees, one second, and back |
| Move the platform to a pose | `5dx controller pose` | Goes to a pose, waits, goes back to the middle |
| Dry run: play a motion file on a simulated platform | `5dx controller play-local` | Plays a file through all limits, without a board, and counts how often one stepped in |
| What is in a motion file? | `5dx controller motion-info` | Length, film, platform, effects of a file |
| USB ports and boards | `5dx controller ports` | Which board is on which port |
| Simulated ESP32 board | `5dx controller esp32-sim` | A pretend board on the network, to try the rest with |
| Simulated Modbus device | `5dx controller modbus-sim` | The same as a Modbus device |
| Simulated UDP device | `5dx controller udp-sim` | The same as a device with a UDP format of its own |
| Check the show service's settings file | `5dx controller check-config` | Is `controller.toml` right |
| Run the show service | `5dx controller run` | Drives platforms and effects without the Editor |

### Motion from video

| Function | Command | |
|---|---|---|
| What kind of video is this? | `5dx extract info` | Size, length, and the format it takes the film for |
| Make a motion file from a video in one go | `5dx extract generate` | Analysis, effects, check and export with one command |
| Check a motion file against a platform | `5dx extract validate` | Does a finished file suit this platform |
| Write the analysis settings to a file | `5dx extract settings` | Every number of the analysis, to change and use again |
| The platform examples in this program | `5dx extract profiles` | Where the examples are, and how far each one moves |

### Effects and DMX

| Function | Command | |
|---|---|---|
| What effects are in a file? | `5dx fx info` | The lanes and cues of a file as a list |
| Put effects into a motion file | `5dx fx embed` | One file out of motion and effects |
| Copy the effects out of a motion file | `5dx fx extract` | The effects alone, to use them again |
| Remove the effects from a motion file | `5dx fx strip` | The same file with motion only |
| Check a programme's effects against a venue | `5dx fx check` | What the limits of a venue do to it, and which devices are missing |
| Play a programme's effects on the devices | `5dx fx play` | Effects and bass, without motion and without the theatre |
| Switch one device on for a moment | `5dx fx fire` | To find out what is where |
| Blackout: everything off | `5dx fx blackout` | Sends zero to every channel of the patch |
| Watch the DMX that arrives here | `5dx fx monitor` | Is anything arriving? On a second computer in the same network |
| Sound outputs and serial ports | `5dx fx devices` | The names to write into a patch |
| Ask the ESP32 effects boards | `5dx fx nodes` | Does the board answer, and what does it have |
| Fixture library: search a device | `5dx fx fixtures search` | By maker, name or kind |
| Fixture library: a device's channels | `5dx fx fixtures show` | Its modes, and what each channel would get |
| Fixture library: a device as patch entry | `5dx fx fixtures entry` | The lines for a patch, or added to one |
| Fixture library: add a device file | `5dx fx fixtures library` | What it holds, and a new device file added to it |
| Write an example venue patch | `5dx fx example-patch` | A patch in which every line is explained |
| Check a venue patch, list its DMX addresses | `5dx fx check-patch` | Is it complete, and the list for the rack |
| Is the venue ready? | `5dx fx ready` | Everything at once, before the doors open |

### Live show: games, picture, sound

| Function | Command | |
|---|---|---|
| Run a live show | `5dx live run` | Platform, fans and shakers follow a game |
| Watch what a game or picture sends | `5dx live monitor` | In words, and nothing moves |
| Check a live show's settings | `5dx live check` | What the settings mean, and whether it can run |
| Play the game's part (a made-up drive) | `5dx live sim` | Sends what a game would send, to try the rest with |
| Games and other sources, and what to switch on | `5dx live sources` | All games, their ports, and the setting in each |
| Write an example live.toml | `5dx live example-config` | A settings file in which every line is explained |
| Sound inputs and screens | `5dx live devices` | What a show can listen to and look at |
| Measure the delay of a picture | `5dx live calibrate` | How late a grabbed picture arrives |
| Sender for your own experience | `5dx live sender` | A small program for Godot, Unity, Python, or the file for FlightGear |
| What is in a recorded session? | `5dx live info` | Length, source, range of the values |
| Make a programme from a recorded session | `5dx live convert` | A `.motion` file from a recording, for the theatre |
| Find where a video begins in a session | `5dx live align` | So that film and recording run together |

### Interactive show

| Function | Command | |
|---|---|---|
| Run an interactive show | `5dx play run` | The session, with its pages for seats, operator and scoreboard |
| Check an interactive show's settings | `5dx play check` | What the file means, and whether it can run |
| Simulated players (and a simulated game) | `5dx play bots` | Players that press buttons and answer, to try the show with |
| What the session is doing | `5dx play status` | State, seats and scores of a running session |
| Send one message to the session | `5dx play send` | An event, a push or a question by hand |
| Interaction plug-in for a Godot game | `5dx play addon` | Writes it into the project of the game |
| Write an example play.toml | `5dx play example-config` | A settings file in which every line is explained |
| The logic blocks and their settings | `5dx play blocks` | Every block with all its settings |

### Streaming

| Function | Command | |
|---|---|---|
| Stream videos to the devices on the network | `5dx stream serve` | Films for every browser in the network, on one clock |
| Will browsers play this video? | `5dx stream check` | What is wrong with it, and what the network must carry |
| Make a video ready for streaming | `5dx stream prepare` | A copy that starts at once, or that every browser can play |
| Make a test video: are the screens in step? | `5dx stream test-video` | With a counter and a flash, to compare screens |
| Test the network with simulated viewers | `5dx stream probe` | As many viewers as you like, without devices |
| Remote control of a running stream | `5dx stream control` | Play, pause and stop from a terminal |
| Certificate for https | `5dx stream cert` | For VR in a headset's browser and a phone's sensors |

### Theatre on this computer

| Function | Command | |
|---|---|---|
| Start the theatre | `5dx theatre up` | The server, the platforms and the venue's effects |
| Switch the theatre off | `5dx theatre down` | Both; the platforms go to the middle first |
| What is running? | `5dx theatre status` | Films, devices, and what is playing |
| Make the theatre's folder | `5dx theatre init` | Made by itself with the first start |
| Add, change or remove a platform | `5dx theatre platform` | Its profile, its board, its name |
| Effects with the show: the patch, off, on | `5dx theatre effects` | The venue's devices run with every film; `--off` at once, also during a show |
| Add a video | `5dx theatre add` | A film with its `.motion` file |
| Remove a video | `5dx theatre remove` | By its code. Your own files stay |
| Play a video by its code | `5dx theatre play` | On every headset and platform together |
| Pause | `5dx theatre pause` | Film and platforms hold where they are |
| Resume | `5dx theatre resume` | Goes on, for all together |
| Stop | `5dx theatre stop` | Ends the show |
| Bring every device back to the clock | `5dx theatre sync` | When one has fallen behind |
| Black screens on or off | `5dx theatre black` | The show goes on underneath |
| Setup files for the VR players | `5dx theatre players` | One file for each headset or screen, for many players at once |
| Let a VR player join | `5dx theatre let-in` | Those that wait, with their digits; or one of them, by its digits |
| Read a log | `5dx theatre log` | The last lines of the server or of the motion part |

### Control Server

| Function | Command | |
|---|---|---|
| Accounts: list | `5dx server user list` | Who may do what |
| Accounts: add | `5dx server user add` | With a name and a role |
| Accounts: new password | `5dx server user passwd` | For somebody who has forgotten it |
| Accounts: change the role | `5dx server user role` | `VIEWER`, `OPERATOR`, `TECHNICIAN` or `ADMIN` |
| Accounts: lock | `5dx server user disable` | It stays in the list, but cannot sign in |
| Accounts: unlock | `5dx server user enable` | It can sign in again |
| Keys for devices | `5dx server device-key` | For a headset or platform on another computer |
| Back up the server | `5dx server backup` | Films, files, accounts and settings in one file; also while it runs |
| Restore a backup | `5dx server restore` | Only while the server is off |
| Check the server's settings file | `5dx server check-config` | Is `server.toml` right |
| Make the data folder and the first account | `5dx server init` | For a server without the Editor |
| Run the Control Server alone | `5dx server serve` | For a computer that only keeps the films and the clock |

</div>

Three more are for people who write software for it: `5dx controller test-vectors`, `5dx fx test-vectors` and `5dx server schema`.

## The platform examples

47 profiles, all on *Show ▸ Platforms*. The numbers are the limits in the file, to each side of the middle: millimetres for surge, sway and heave, degrees for roll, pitch and yaw. A dash means that this platform cannot move that way. Every number is an example: measure yours.

<div class="ref">

### Servo models for the table

| Name | Surge | Sway | Heave | Roll | Pitch | Yaw | File |
|---|---|---|---|---|---|---|---|
| Small servo hexapod | 12 | 12 | 10 | 8 | 8 | 11 | `example-rotary-6dof` |
| Two micro servos: roll, pitch | – | – | – | 15 | 6 | – | `servo-2dof-micro-arduino` |
| Three micro servos: up/down, tilt | – | – | 6 | 6 | 6 | – | `servo-3dof-micro-arduino` |
| Six servos that turn 120 degrees | 21 | 21 | 9 | 9 | 8 | 15 | `servo-6dof-120deg-arduino` |
| Six servos that turn 270 degrees | 21 | 21 | 9 | 9 | 8 | 15 | `servo-6dof-270deg-esp32-usb` |
| Six RC linear servos, 50 mm | 24 | 23 | 13 | 11 | 11 | 15 | `servo-6dof-linear-arduino` |
| Six servos, long horns | 38 | 40 | 16 | 13 | 13 | 15 | `servo-6dof-long-horns-arduino` |
| Six micro servos, Arduino | 11 | 12 | 5 | 7 | 7 | 15 | `servo-6dof-micro-arduino` |
| Six micro servos, ESP32 | 11 | 12 | 5 | 7 | 7 | 15 | `servo-6dof-micro-esp32-usb` |
| Six micro servos, ESP32 Wi-Fi | 11 | 12 | 5 | 7 | 7 | 15 | `servo-6dof-micro-esp32-wifi` |
| Six micro servos, servo shield | 11 | 12 | 5 | 7 | 7 | 15 | `servo-6dof-micro-shield` |
| Six standard servos, Arduino Mega | 21 | 21 | 9 | 9 | 8 | 15 | `servo-6dof-standard-arduino` |
| Six standard servos, Nano copy | 21 | 21 | 9 | 9 | 8 | 15 | `servo-6dof-standard-nano` |
| Six strong servos, 25-35 kg cm | 30 | 31 | 14 | 9 | 8 | 15 | `servo-6dof-strong-esp32-usb` |

### Electric

| Name | Surge | Sway | Heave | Roll | Pitch | Yaw | File |
|---|---|---|---|---|---|---|---|
| One seat, six motors with cranks | 43 | 41 | 32 | 3 | 3 | 5 | `crank-6dof-one-seat-modbus` |
| One seat, six cranks | 43 | 41 | 32 | 3 | 3 | 5 | `crank-6dof-one-seat-udp` |
| One seat, two actuators | – | – | – | 10 | 9 | – | `electric-2dof-seat-esp32` |
| Bench for four, three actuators | – | – | 77 | 6 | 6 | – | `electric-3dof-bench-modbus` |
| One seat, three actuators | – | – | 46 | 7 | 6 | – | `electric-3dof-seat-esp32` |
| Racing rig, four corners | – | – | 30 | 5 | 3 | – | `electric-4corner-rig-esp32` |
| Racing rig, sliding rear end | – | – | 23 | 4 | 1 | 3 | `electric-4dof-rig-traction-udp` |
| Desktop hexapod, 100 mm | 49 | 46 | 28 | 10 | 9 | 10 | `electric-6dof-desktop-esp32` |
| Four seats, 400 mm | 150 | 140 | 130 | 6 | 7 | 10 | `electric-6dof-four-seats-modbus` |
| Simulator base, 600 mm | 200 | 200 | 220 | 7 | 7 | 9 | `electric-6dof-long-stroke-udp` |
| One-seat hexapod, 150 mm | 65 | 64 | 45 | 5 | 5 | 10 | `electric-6dof-one-seat-esp32` |
| Bought base that takes a pose | 100 | 100 | 79 | 5 | 6 | 9 | `electric-6dof-pose-udp` |
| Two seats with buttons, 200 mm | 82 | 81 | 62 | 5 | 6 | 9 | `electric-6dof-two-seats-buttons` |
| Example electric 2-DOF seat | – | – | – | 9 | 9 | – | `example-electric-2dof` |
| Example electric hexapod | 120 | 120 | 100 | 10 | 10 | 11 | `example-electric-6dof` |

### Hydraulic

| Name | Surge | Sway | Heave | Roll | Pitch | Yaw | File |
|---|---|---|---|---|---|---|---|
| Example hydraulic hexapod | 120 | 120 | 100 | 10 | 10 | 11 | `example-hydraulic-6dof` |
| Rocking floor, two cylinders | – | – | – | 9 | 5 | – | `hydraulic-2dof-rocker-modbus` |
| Theatre floor, 12 seats | – | – | 120 | 6 | 5 | – | `hydraulic-3dof-theatre-12-seats` |
| Four seats, six cylinders | 110 | 110 | 97 | 6 | 6 | 9 | `hydraulic-6dof-esp32` |
| Ride capsule, 800 mm | 270 | 270 | 280 | 7 | 8 | 10 | `hydraulic-6dof-ride-udp` |

### Pneumatic

| Name | Surge | Sway | Heave | Roll | Pitch | Yaw | File |
|---|---|---|---|---|---|---|---|
| Example pneumatic 3-DOF seat | – | – | 50 | 7 | 7 | – | `example-pneumatic-3dof` |
| Example on/off pneumatic seat | – | – | 40 | 6 | 6 | – | `example-pneumatic-onoff-3dof` |
| One seat, two cylinders | – | – | – | 10 | 6 | – | `pneumatic-2dof-seat-esp32` |
| Capsule, six cylinders | 92 | 90 | 68 | 5 | 6 | 9 | `pneumatic-6dof-capsule-modbus` |
| Cinema seat, two valves | – | – | – | 7 | 4 | – | `pneumatic-onoff-2dof-seat-esp32` |
| Cinema seat, three valves | – | – | 33 | 6 | 5 | – | `pneumatic-onoff-3dof-seat-udp` |
| Row of cinema seats, four valves | – | – | 33 | 3 | 4 | – | `pneumatic-onoff-4corner-row-modbus` |

### Simulated, no hardware

| Name | Surge | Sway | Heave | Roll | Pitch | Yaw | File |
|---|---|---|---|---|---|---|---|
| Six micro servos, simulated | 11 | 12 | 5 | 7 | 7 | 15 | `servo-6dof-micro-simulated` |
| Seat, two actuators, simulated | – | – | – | 10 | 9 | – | `simulation-2dof-seat` |
| Seat, three actuators, simulated | – | – | 46 | 7 | 6 | – | `simulation-3dof-seat` |
| Simulated hexapod (testing only) | 120 | 120 | 100 | 10 | 10 | 11 | `simulation-6dof` |
| Hydraulic hexapod, simulated | 110 | 110 | 97 | 6 | 6 | 9 | `simulation-hydraulic-6dof` |
| Cinema seat on valves, simulated | – | – | 33 | 6 | 5 | – | `simulation-pneumatic-onoff-seat` |

</div>

## Kinds of files

| Ending | What it is |
|---|---|
| `.5dx` | a project: everything you made, without the film |
| `.motion` | a programme: motion, vibration, bass, effects |
| `.fx.json` | effects alone |
| `.5dlive` | a recorded live session |
| `.toml` | settings: platform, patch, live show, interactive show, services |
| `.json` | settings of the analysis; setup files and settings of the players |

## Ports

For a firewall. Nothing is opened to the internet, and nothing needs it.

| Port | For |
|---|---|
| 8080 TCP | the theatre and its web page; a stream |
| 47830 UDP | players that look for the theatre ([chapter 22](22-headsets.md#join-a-theatre)) |
| 47020 TCP | an interactive show: seats, operator, scoreboard, the game |
| 47020 UDP | an interactive show: the game's telemetry |
| 47000 UDP | the boards of the platforms |
| 47002 UDP | effects through ESP32 boards |
| 5568 UDP, 6454 UDP | sACN, Art-Net |
| the games' ports | [chapter 10](10-live.md#games) |

A stream and the theatre both use 8080. If both run on one computer, give the stream another port.

## Words

| Word | Meaning here |
|---|---|
| **Actuator** | whatever moves the platform: servo, electric motor, hydraulic or pneumatic cylinder |
| **Axis** | one of the six ways to move: surge, sway, heave, roll, pitch, yaw |
| **Bass track** | the low part of the film's sound, for shakers |
| **Board** | the Arduino or ESP32 between the computer and the actuators |
| **Code** | the number of a film in the theatre; the same as the programme number |
| **Control Server** | the part of the theatre that keeps the films and the clock |
| **Cue** | an effect that is on from here to there |
| **DMX** | the usual cable language of light, fog and effect devices: 512 channels are one universe |
| **Drift** | how far a device is off the common clock |
| **Hexapod** | a platform on six legs; it moves in all six axes. Also called Stewart platform |
| **Horn** | the arm on the shaft of a servo |
| **Lane** | one row of the timeline |
| **Level curve** | an effect that rises and falls, such as wind |
| **Neutral** | the middle position of the platform |
| **Patch** | the file that says which device hangs where |
| **Profile** | the file that describes a platform |
| **Programme** | a `.motion` file |
| **Show service** | the part that drives platforms and effects without the Editor |
| **Telemetry** | what a game sends about its vehicle: speed, turning, bumps |
