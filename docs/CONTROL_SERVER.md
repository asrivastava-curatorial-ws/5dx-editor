# The Control Server in the Editor

The Control Server keeps the theatre's videos under their **codes** (1, 2, 3 …), holds the master
clock, and tells every headset and every motion controller which code to play and when. It is
part of 5Dx Editor, with a window of its own: **5 Control Server…** in the Editor (menu
*Server*, `Ctrl+Shift+K`).

It speaks protocol `5dx/1` 1.0.0 ([PROTOCOL.md](PROTOCOL.md)): 5Dx Player and this Editor's
show service (`5dx controller run`) connect to it. Its own web page, users, audit log and
backup have guides of their own ([server/OPERATOR_GUIDE.md](server/OPERATOR_GUIDE.md),
[server/ADMIN_GUIDE.md](server/ADMIN_GUIDE.md), [server/API.md](server/API.md),
[server/BACKUP.md](server/BACKUP.md)).

![The Control Server window: two videos under their codes, video 1 playing on a platform](images/editor-server.png)

## 1. The theatre on this computer

One computer can be the whole theatre: it makes the programmes (the Editor), keeps and plays them
(the Control Server) and drives the motion platforms that are plugged into it (the motion
controller, `5dx controller run`). The window starts the last two as **processes of their own**:
they keep running when the Editor is closed, and the window finds them again when it is opened.
(Started from the AppImage they keep its files mounted until **Switch off** or `5dx theatre
down`; a new version of the AppImage is used from the next **Start the theatre** on.)

Everything of a theatre is in one folder, by default `~/5Dx/theatre` (*Folder…*, or the
environment variable `FIVEDX_THEATRE`):

| In the folder | What it is |
|---|---|
| `theatre.toml` | what you set: the port, the number of players, the motion platforms this computer drives, the password of the server's account `admin` |
| `server.toml`, `controller.toml` | written from it each time the theatre is started — for `5dx server … serve` and `5dx controller run` |
| `server-data/` | the server's database, its secret (the devices' keys come from it) and the videos |
| `controller-cache/` | the motion files the motion controller has fetched from the server |
| `players/` | a `config.json` for each VR player |
| `logs/`, `run/` | `server.log`, `controller.log`; the numbers of the running processes |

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
```

## 2. The window

| Part | What it does |
|---|---|
| **Start the theatre** / **Switch off** | starts (stops) the Control Server and, if a platform is set up, the motion controller. The two badges say what runs |
| **Videos by code** | the server's videos. **Add a video…** takes a video and the `.motion` file exported for it; the code is the *Programme ID* the `.motion` file was exported with (Programme tab). The server checks that the two belong together (the video's checksum, the length, the code) and says what does not fit. A video under the same code is replaced |
| **The show** | **Play** sends the chosen code to every device: they start together, a few seconds later, on the server's clock. **Pause**, **Resume**, **Stop**, **Sync all** (a headset that joined late), **Black screens** |
| **Devices** | every headset (`VR-01` …) and platform (`PLATFORM-01` …): connected or not, what it does, which video, how far it is off the clock, what it says. **Player setup files…** writes each player's `config.json` |
| **This computer's motion platforms** | the platforms plugged into this computer: a name, a profile, and where its board is (**Add…**, **Change…**, **Remove**). *Board* is a choice: **As the profile says**; **On a USB cable** - the port, from the list of this computer's USB ports (**Look again** after plugging the board in; a port can also be typed), and the kind of board on it, ESP32 or Arduino; or **At another address** (a board on the network). While the theatre runs, a change restarts the motion controller |
| **Web page**, **Copy password** | the server's own page in the browser (users, the log of commands, every detail of a device); it asks for the user `admin` and the password that *Copy password* puts on the clipboard |

The devices fetch what they need by themselves: a headset downloads every published video once and
keeps it; the motion controller fetches the `.motion` files. During a show only codes and times
travel over the network.

## 3. The same on the command line

```bash
5dx theatre init --port 8080 --players 2          # the folder and its theatre.toml (-d FOLDER: another folder)
5dx theatre platform --profile my-platform.toml   # this computer drives PLATFORM-01 (--id, --usb PORT --board arduino,
                                                  # --address, --simulate, --remove)
5dx theatre up                                    # start the Control Server and the motion controller
5dx theatre add ride.mp4 ride.motion --title "The ride"     # under the code the .motion file carries
5dx theatre status                                # what runs, the videos, the devices
5dx theatre play 1                                # ... pause, resume, stop, sync, black on|off
5dx theatre players --address 192.168.10.2        # players/VR-01.json ..: copy each onto its headset as config.json
5dx theatre log server                            # the last lines of a log (or: controller)
5dx theatre down                                  # stop both
```

`5dx theatre -d FOLDER …` works on another folder. Every command says what the server answered;
a refusal (a video that does not fit its motion file, a pause before the start) is given in words.

## 4. Headsets and other computers

* **5Dx Player**: give each headset its `config.json` from `players/` — its name, this
  computer's address on the headsets' network, its key:
  `adb push players/VR-01.json /sdcard/Android/data/org.fivedx.player/files/config.json`
  (the player's own INSTALL.md, section 4). Open port 8080 of this computer for the theatre's network.
* **Platforms on another computer**: run the show service there with a `controller.toml` whose
  `server_url` is this computer's address ([PLATFORM_CONFIGURATION.md](PLATFORM_CONFIGURATION.md) §1);
  the platform's key is printed by `5dx server -c server.toml device-key PLATFORM-03`.
* **Effects** (DMX devices, bass) belong to the show service's configuration (`[effects]` in
  `controller.toml`, [VENUE.md](VENUE.md)); the theatre folder writes a motion-only `controller.toml`.
  For a venue with effects, run `5dx controller run` with your own `controller.toml` and use the
  window (or `5dx theatre up --no-controller`) for the server alone.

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
window itself is tested the same way
(`tests/server/test_server_window.py`). `integration/run_arduino_integration.py` does it with a board on
a (pseudo) USB port: the Arduino firmware as a program on the PC. Not tested: real headsets, real
boards, a network between them.
