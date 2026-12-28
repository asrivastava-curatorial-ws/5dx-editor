# The Control Server in the Editor

The Control Server keeps the theatre's videos under their **codes** (1, 2, 3 …), holds the master
clock, and tells every headset and every motion controller which code to play and when. It is
part of 5Dx Editor, with a page of its own: *Show ▸ Theatre* (`Ctrl+Shift+K`; it can also stand in
a window of its own).

It speaks protocol `5dx/1` 1.0.0 ([PROTOCOL.md](PROTOCOL.md)): 5Dx Player and this Editor's
show service (`5dx controller run`) connect to it. Its own web page, users, audit log and
backup have guides of their own ([server/OPERATOR_GUIDE.md](server/OPERATOR_GUIDE.md),
[server/ADMIN_GUIDE.md](server/ADMIN_GUIDE.md), [server/API.md](server/API.md),
[server/BACKUP.md](server/BACKUP.md)).

![The Theatre page: two videos under their codes, video 1 playing on a platform and on the venue's devices](images/editor-server.png)

## 1. The theatre on this computer

One computer can be the whole theatre: it makes the programmes (the Editor), keeps and plays them
(the Control Server) and drives the motion platforms that are plugged into it and the venue's
effects (the motion controller, `5dx controller run`). The page starts the last two as **processes of their own**:
they keep running when the Editor is closed, and the Editor finds them again when it is opened.
(Started from the AppImage they keep its files mounted until **Switch off** or `5dx theatre
down`; a new version of the AppImage is used from the next **Start the theatre** on.)

Everything of a theatre is in one folder, by default `~/5Dx/theatre` (*Folder…*, or the
environment variable `FIVEDX_THEATRE`):

| In the folder | What it is |
|---|---|
| `theatre.toml` | what you set: the port, the number of players, the motion platforms this computer drives, the venue's patch, the password of the server's account `admin` |
| `server.toml`, `controller.toml` | written from it each time the theatre is started — for `5dx server … serve` and `5dx controller run` |
| `server-data/` | the server's database, its secret (the devices' keys come from it) and the videos |
| `controller-cache/` | the motion files the motion controller has fetched from the server |
| `players/` | a `config.json` for each VR player |
| `logs/`, `run/` | `server.log`, `controller.log`; the numbers of the running processes; `run/effects-off` while the effects are switched off |

```toml
# theatre.toml
[server]
port = 8080                 # the headsets, the motion controller and the web page connect here
admin_password = "…"        # of the account "admin"
players = 2                 # VR-01 .. are shown and get setup files

[[platforms]]               # a motion platform this computer drives
id = "PLATFORM-01"
profile = "/home/me/my-platform.toml"
address = "serial:///dev/ttyACM0?board=arduino"   # only if it is not the profile's own address: a USB port and the
                            # board on it (board=esp32 | arduino), or udp://192.168.10.101:47000
# driver = "simulation"     # no board at all: simulated actuators, to try things out

[effects]                   # the venue's fans, fog, light and shakers run with every show
patch = "/home/me/5Dx/venue.toml"
# buttons_to = "ws://127.0.0.1:47020/ws"          # questions in a film: the boards' seat buttons (PLAY.md §9)

[show]
platforms_earlier_s = 0.04  # the platforms start this much earlier, to make up for their own delay (0 to 0.2)
```

## 2. The page

| Part | What it does |
|---|---|
| **Start the theatre** / **Switch off** | starts (stops) the Control Server and, if a platform or a venue patch is set up, the motion controller. The signs beside the buttons say what runs: *Server*, *Motion*, *Effects* |
| **Videos by code** | the server's videos. **Add a video…** takes a video and the `.motion` file exported for it; the code is the *Programme number* the `.motion` file was exported with (*Video ▸ Details*). The server checks that the two belong together (the video's checksum, the length, the code) and says what does not fit. A video under the same code is replaced |
| **The show** | **Play** sends the chosen code to every device: they start together, a few seconds later, on the server's clock. **Pause**, **Resume**, **Stop**, **Sync all** (a headset that joined late), **Black screens** |
| **A player wants to join** | shown while a player waits: its four digits, what it is, a name for it (**VR-01** …), **Let it in**, **Refuse**. Compare the digits with the player's. It then gets its name and its key and is connected; no setup file is needed (5Dx Player 6.0) |
| **Devices** | every headset (`VR-01` …) and platform (`PLATFORM-01` …): connected or not, what it does, which video, how far it is off the clock, what it says. **Setup files for the players…** writes each player's `config.json` |
| **Effects** | the venue's patch ([VENUE.md](VENUE.md)): **Choose…** takes a file, or the one that is open in the Editor. The motion controller then drives its devices with every programme that has effects. The card says how they stand and which are on now. **Effects off** darkens all of them at once, also during a show; film and platforms go on. A start of the theatre switches them on |
| **Motion platforms** | the platforms plugged into this computer: a name, a profile, and where its board is (**Add…**, **Change…**, **Remove**). *Board* is a choice: **As the profile says**; **On a USB cable** - the port, from the list of this computer's USB ports (**Look again** after plugging the board in; a port can also be typed), and the kind of board on it, ESP32 or Arduino; or **At another address** (a board on the network). While the theatre runs, a change restarts the motion controller |
| **More ▸ Bring the platforms into step…** | how much earlier the platforms start than the picture, 0 to 200 ms |
| **Web page**, **Copy password** | the server's own page in the browser (users, the log of commands, every detail of a device); it asks for the user `admin` and the password that *Copy password* puts on the clipboard |

The devices fetch what they need by themselves: a headset downloads every published video once and
keeps it; the motion controller fetches the `.motion` files. During a show only codes and times
travel over the network.

## 3. The same on the command line

```bash
5dx theatre init --port 8080 --players 2          # the folder and its theatre.toml (-d FOLDER: another folder)
5dx theatre platform --profile my-platform.toml   # this computer drives PLATFORM-01 (--id, --usb PORT --board arduino,
                                                  # --address, --simulate, --remove)
5dx theatre effects venue.toml                    # the venue's devices run with every show (--remove: no longer)
5dx theatre up                                    # start the Control Server and the motion controller: platforms and effects
5dx theatre add ride.mp4 ride.motion --title "The ride"     # under the code the .motion file carries
5dx theatre status                                # what runs, the videos, the devices
5dx theatre play 1                                # ... pause, resume, stop, sync, black on|off
5dx theatre effects --off                         # all effects off at once, also during a show (--on: on again)
5dx theatre init --platforms-earlier 0.04         # the platforms start 40 ms before the picture
5dx theatre let-in                                # players that wait to join, and their codes
5dx theatre let-in 4821 --as VR-02                # let the one that shows 4821 in as VR-02
5dx theatre players --address 192.168.10.2        # players/VR-01.json ..: copy each onto its headset as config.json
5dx theatre log server                            # the last lines of a log (or: controller)
5dx theatre down                                  # stop both
```

`5dx theatre -d FOLDER …` works on another folder. Every command says what the server answered;
a refusal (a video that does not fit its motion file, a pause before the start) is given in words.

## 4. Headsets and other computers

* **5Dx Player 6.0** joins by itself: on its page *Theatre* it finds this computer (or takes its address), shows four
  digits, and is let in on the page Theatre here. For that this computer's firewall must let UDP port 47830 and TCP
  port 8080 in. `joining = false` under `[devices]` in `server.toml` switches it off.
* **With a setup file** (many players at once, or 5Dx Player 5.1): give each headset its `config.json` from `players/`
  — its name, this computer's address on the headsets' network, its key:
  `adb push players/VR-01.json /sdcard/Android/data/org.fivedx.player/files/config.json`
  (the player's INSTALL.md, section 3).
* **Platforms on another computer**: run the show service there with a `controller.toml` whose
  `server_url` is this computer's address ([PLATFORM_CONFIGURATION.md](PLATFORM_CONFIGURATION.md) §1);
  the platform's key is printed by `5dx server -c server.toml device-key PLATFORM-03`.
* **Effects** follow a platform's place in the film: when the platform has a fault, or its emergency stop is in, fog
  and flashes stay off too. A theatre without a platform gets one that nobody sees (simulated; `EFFECTS` in the list of
  devices, or the names that an ESP32 patch gives its boards), so that the devices run there as well. A patch that cannot be
  used never keeps the platforms from running: the sign *Effects* is red, and the card says what is wrong.
* **A show service of your own** (another control rate, more servers, a platform with its key in a file): run
  `5dx controller run` with your own `controller.toml`, and `5dx theatre up --no-controller` for the server alone. Never both:
  a board and a device have one sender.

## 5. The server alone, as a service

On a server PC without the Editor's window, install the package with its `server` extra and run the
server under systemd (`deploy/systemd/fivedx-server.service`):

```bash
pip install ".[server]"                        # in the unzipped 5Dx-Editor folder: FastAPI, Uvicorn, SQLAlchemy - nothing of the desktop
5dx server -c /etc/fivedx/server.toml init      # the data folder and the first account
5dx server -c /etc/fivedx/server.toml serve     # (= 5dx-server ...)
```

`config/server.example.toml` lists every key. Backup and restore: `5dx server backup`,
`5dx server restore` ([server/BACKUP.md](server/BACKUP.md)).

## 6. What was checked

`integration/run_theatre_integration.py` runs a whole theatre on one PC, without hardware: the
Control Server and the motion controller started by `5dx theatre up`, a simulated ESP32 of a
platform on servo arms reached over UDP (after `nudge` and `pose` on the same board), two simulated
headsets, two programmes made with `5dx extract generate`. It plays code 1, pauses, resumes,
changes to code 2 and stops; the headsets' pictures stay within 40 ms of the server's clock. The
venue's DMX goes to a node that listens: wind and fog leave within 60 ms of their place in the film, and *off* darkens
them in the middle of the show. The page itself is tested the same way
(`tests/server/test_server_window.py`). `integration/run_arduino_integration.py` does it with a board on
a (pseudo) USB port: the Arduino firmware as a program on the PC. Not tested: real headsets, real
boards, real effect devices, a network between them.
