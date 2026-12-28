# Installing 5Dx Editor

The same program is installed in two places, with different parts of it in use:

| Machine | Used for | Needs |
|---|---|---|
| **Workstation** (where programmes are made) | the Editor, analysis with scene detection, live testing | a desktop; any recent 4-core CPU, 8 GB RAM. No graphics card is needed: everything runs on the processor |
| **Show PC** (in the theatre) | `5dx controller run` as a service | Linux, wired network; no desktop needed |

Read the safety section of [README.md](README.md) before connecting actuators or effect devices.

The packages contain everything - their own Python, Qt, every library, the two scene-detection models - and
never use the Internet: copy the one file to a computer without any network and it works.

| System | Package | |
|---|---|---|
| Ubuntu 24.04 and later, Kubuntu, Linux Mint 22, Debian 13 | `5dx-editor_6.0.0_amd64.deb` | §1 |
| any other Linux (x86_64) | `5Dx-Editor-6.0.0-x86_64.AppImage` | §2 |
| Windows 10 and 11 | `5Dx-Editor-6.0.0-windows-x64-setup.exe`, or the ZIP | [docs/WINDOWS.md](docs/WINDOWS.md) |
| anything with Python 3.12 or newer | this source package | §3 |

They are on the project's *Releases* page: a workflow on GitHub builds them for every version.

## 1. Ubuntu, Kubuntu, Mint, Debian

```bash
sudo apt install ./5dx-editor_6.0.0_amd64.deb      # (the ./ matters: a file, not a name in the archive)
5dx                                                # the Editor - or "5Dx Editor" in the menu
5dx --help                                         # the command line
man 5dx
```

apt installs what is missing of the system's own libraries (OpenGL, X11). The program is in `/opt/5dx-editor`,
with the documents, the example configurations and the boards' firmware under `/opt/5dx-editor/share`. The
package also

* opens `.5dx`, `.motion` and `.5dlive` files with a double-click;
* lets whoever sits at the computer use **Arduino and ESP32 boards on USB at once** - no `dialout` group, no new
  login - and keeps ModemManager from talking to them (`/usr/lib/udev/rules.d/70-5dx-editor.rules`).

A newer version is installed over it in the same way. `sudo apt remove 5dx-editor` removes the program; your
projects, `~/5Dx` and your preferences stay. How the package is made: `packaging/deb/build-deb.sh`.

For the show service from this package, use `/usr/bin/5dx` where §4 says `/opt/fivedx-motion/venv/bin/5dx`, and leave
out the two lines that make the virtual environment.

## 2. The AppImage (any Linux, x86_64) — nothing to install

```bash
chmod +x 5Dx-Editor-6.0.0-x86_64.AppImage
./5Dx-Editor-6.0.0-x86_64.AppImage                 # the Editor
./5Dx-Editor-6.0.0-x86_64.AppImage --help          # the command line
```

It contains its own Python, Qt, every library and the two scene-detection models, and never uses
the Internet: copy the one file to a computer without any network and everything works, scene
detection included. On a system
without FUSE (some servers, containers) add `--appimage-extract-and-run`, or extract it once with
`--appimage-extract` and run `squashfs-root/AppRun` — that is also the recommended way to run the
show service from it. Details, licences and how to build it: [docs/APPIMAGE.md](docs/APPIMAGE.md).

Optional conveniences:

```bash
mkdir -p ~/.local/bin && cp 5Dx-Editor-6.0.0-x86_64.AppImage ~/.local/bin/
ln -sf 5Dx-Editor-6.0.0-x86_64.AppImage ~/.local/bin/5dx           # `5dx ...` in any terminal
ln -sf 5Dx-Editor-6.0.0-x86_64.AppImage ~/.local/bin/5dx-extract   # two of its parts as commands of their own
ln -sf 5Dx-Editor-6.0.0-x86_64.AppImage ~/.local/bin/5dx-motion
```

## 3. From this package (Linux, Windows; Python 3.12 or newer)

Install only what the machine needs:

| Command | Installs | For |
|---|---|---|
| `pip install ".[studio]"` | everything: desktop application, video analysis, scene detection (without its model files, see below), sound decoding, bass preview, USB DMX | workstation |
| `pip install ".[show]"` | show service + sound-card output + USB/serial | show PC with bass shakers or USB DMX / serial ESP32 links |
| `pip install ".[server]"` | the Control Server alone (FastAPI, Uvicorn, SQLAlchemy); part of `studio` | a server PC without the Editor ([docs/CONTROL_SERVER.md](docs/CONTROL_SERVER.md) §5) |
| `pip install .` | show service, network DMX (sACN / Art-Net), effects tools — NumPy, Pydantic and websockets only | show PC |

### Workstation, Linux

```bash
unzip 5Dx-Editor-6.0.0.zip && cd 5Dx-Editor
python3 -m venv ~/venvs/fivedx && . ~/venvs/fivedx/bin/activate
pip install ".[studio]"
5dx --version
5dx &                                  # the Editor
```

**Scene models.** The two model files for finding rain, fog, fire and the other scenes (203 MB)
are in the packages for Ubuntu, Linux and Windows but not in this source package. Without them everything else works and the
Editor says that scenes cannot be looked for. To make them (once; downloads 720 MB from GitHub,
checked against checksums; no PyTorch needed):

```bash
pip install onnx
python packaging/models/build_models.py --out ~/.local/share/5dx-editor/models
```

Details and the models' origin: [docs/SCENE_DETECTION.md](docs/SCENE_DETECTION.md) §5.

If the window does not open and the message mentions the Qt "xcb" platform plugin, install the
X11 helper libraries (the packages take care of that themselves):

```bash
sudo apt install -y libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libegl1   # Debian/Ubuntu/Kubuntu
sudo dnf install -y xcb-util-cursor libxkbcommon-x11 xcb-util-wm xcb-util-keysyms                         # Fedora
```

### Workstation, Windows (PowerShell)

```powershell
Expand-Archive 5Dx-Editor-6.0.0.zip -DestinationPath .
cd 5Dx-Editor
py -3.12 -m venv $env:USERPROFILE\venvs\fivedx
& $env:USERPROFILE\venvs\fivedx\Scripts\Activate.ps1
pip install ".[studio]"
5dx
```

The Editor, extraction, the effects tools and network DMX are written to work on Windows as well,
but this release was tested on Linux only. The show service is developed and tested on Linux; run
the show PC on Linux. The `.exe` programs and their installer are built by a workflow on GitHub:
[docs/WINDOWS.md](docs/WINDOWS.md).

### Offline installation

On a connected machine with the same operating system, CPU type and Python version:

```bash
pip download ".[studio]" -d vendor            # or ".[show]" / "."
```

Copy the folder with `vendor/` to the offline machine, then
`pip install --no-index --find-links vendor ".[studio]"`.

## 4. Show PC

### Requirements

| Item | Requirement |
|---|---|
| Computer | Linux PC or industrial PC (x86_64 or arm64). One process can run all 20 platforms; at 100 Hz each platform costs roughly 3–5 % of one CPU core. The effects add one thread (40 DMX frames per second, well under 1 % of a core) |
| Network | static IP; wired Ethernet to the Control Server (TCP 8080; 5Dx Player finds it over UDP 47830) and the ESP32 bridges (UDP 47000). DMX over the network (sACN, Art-Net) on the same or — better — a separate effects network |
| Per platform | an ESP32 actuator bridge and six electric servo actuators with drives (docs/ESP32_PROTOCOL.md) |
| Effects (optional) | **either** from the PC: a DMX node (sACN or Art-Net) or a USB DMX interface (Enttec DMX USB Pro compatible); for bass shakers a sound card or USB audio interface and an amplifier — **or** through the ESP32 boards: an RS-485 driver for a DMX line and an I2S audio converter with an amplifier on each board that has devices (UDP 47002; docs/ESP32_EFFECTS_LINK.md). Both can be mixed for sound |

### New installation

```bash
unzip 5Dx-Editor-6.0.0.zip && cd 5Dx-Editor
sudo useradd --system --home-dir /var/lib/fivedx-motion --create-home --shell /usr/sbin/nologin fivedx-motion
sudo python3 -m venv /opt/fivedx-motion/venv
sudo /opt/fivedx-motion/venv/bin/pip install ".[show]"
/opt/fivedx-motion/venv/bin/5dx --version

sudo install -d -m 0750 -o fivedx-motion -g fivedx-motion /etc/fivedx-motion /etc/fivedx-motion/keys /etc/fivedx-motion/effects
sudo install -d -m 0750 -o fivedx-motion -g fivedx-motion /var/lib/fivedx-motion/cache
sudo cp -r config/platforms /etc/fivedx-motion/
sudo cp config/controller.example.toml /etc/fivedx-motion/controller.toml
sudo sed -i 's|^cache_dir = .*|cache_dir = "/var/lib/fivedx-motion/cache"|' /etc/fivedx-motion/controller.toml
```

1. **Platforms.** Make a platform profile for your platform type (copy
   `platforms/example-electric-6dof.toml`, enter the real geometry, actuator data and limits —
   docs/PLATFORM_CONFIGURATION.md). Edit `/etc/fivedx-motion/controller.toml`: `server_url`,
   one `[[platforms]]` entry per platform.
2. **Device keys** (on the Control Server host), one file per platform:

   ```bash
   # on the server:
   5dx-server device-key PLATFORM-01 PLATFORM-02 > platform-keys.txt
   # on the show PC (copy platform-keys.txt over first):
   while IFS=$'\t' read -r id key; do
     printf '%s\n' "$key" | sudo tee "/etc/fivedx-motion/keys/${id}.key" >/dev/null
   done < platform-keys.txt
   sudo chown fivedx-motion: /etc/fivedx-motion/keys/*.key && sudo chmod 600 /etc/fivedx-motion/keys/*.key
   rm platform-keys.txt
   ```

3. **Effects (optional — skip this step for a motion-only theatre).** Write the venue patch and
   switch it on:

   ```bash
   /opt/fivedx-motion/venv/bin/5dx fx example-patch | sudo tee /etc/fivedx-motion/effects/patch.toml >/dev/null
   #   devices and shakers on the ESP32 boards instead:  5dx fx example-patch --esp32 | sudo tee …
   sudoedit /etc/fivedx-motion/effects/patch.toml          # your devices: docs/EFFECTS_GUIDE.md
   sudo tee -a /etc/fivedx-motion/controller.toml >/dev/null <<'CONF'

   [effects]
   patch = "effects/patch.toml"
   reference_platform = "PLATFORM-01"
   CONF
   ```

4. **Check everything.** `check-config` prints the platforms and, with effects, the DMX address
   table of the venue; it reports errors of the patch without preventing the motion-only start.

   ```bash
   sudo -u fivedx-motion /opt/fivedx-motion/venv/bin/5dx controller check-config -c /etc/fivedx-motion/controller.toml
   sudo -u fivedx-motion /opt/fivedx-motion/venv/bin/5dx controller check-platform /etc/fivedx-motion/platforms/my-platform.toml
   ```

5. **Service.**

   ```bash
   sudo install -m 0644 deploy/systemd/fivedx-motion.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now fivedx-motion
   sudo journalctl -u fivedx-motion -f
   ```

   The platforms appear on the Control Server dashboard as PLATFORM-01 …, state READY once their
   ESP32 bridge answers. With effects configured, each platform's details on the server show an
   `effects` block (running, playing, output, errors, fixtures held by a limit).

### Coming from Extended 4D Editor 3.x or earlier

5Dx Editor is installed as a new installation, as above: its service, the service's user and
its folders have other names, and it talks to the boards and the players in other words. The
platform profiles, the keys and the venue patch are copied into the new folders unchanged; the
boards are flashed again and the players installed again. Every step, and how to remove the
earlier installation: [docs/MIGRATION.md](docs/MIGRATION.md).

### A live show from a game, a simulator or a picture (optional)

The show PC can drive the same platforms and effects itself from a running game — without the
Control Server and instead of the show service, which must be stopped meanwhile: two programs
must not command the same boards. [docs/LIVE.md](docs/LIVE.md) is the guide.

```bash
/opt/fivedx-motion/venv/bin/5dx live example-config | sudo tee /etc/fivedx-motion/live.toml >/dev/null
sudoedit /etc/fivedx-motion/live.toml       # the game's format and port; platforms and patch come from controller.toml
sudo systemctl stop fivedx-motion
L="sudo -u fivedx-motion /opt/fivedx-motion/venv/bin/5dx live"
$L check -c /etc/fivedx-motion/live.toml
$L monitor -c /etc/fivedx-motion/live.toml  # the directions, once per game - nothing moves (LIVE.md §4)
$L run -c /etc/fivedx-motion/live.toml      # the show: Space holds and releases, q ends
sudo systemctl start fivedx-motion          # back to programmes from the Control Server
```

The game sends to the show PC's address; open its UDP port there (the ports:
[docs/TELEMETRY_FORMATS.md](docs/TELEMETRY_FORMATS.md)). Telemetry needs nothing beyond this
installation. A picture as source, the live window and making programmes of recorded sessions
need the workstation packages (`".[studio]"`) or the AppImage. For recordings give a folder the
service user may write to, e.g. `record = "/var/lib/fivedx-motion/sessions"`.

### Videos for the devices on the network (optional)

The same installation can offer videos to phones, tablets, computers, televisions and the browsers
of headsets, on one clock — by itself, or in step with the theatre's show
([docs/STREAMING.md](docs/STREAMING.md)). It runs beside the show service as a process of its own:

```bash
sudo install -d -m 0755 /srv/programmes                          # the videos (and an optional stream.toml) go here
/opt/fivedx-motion/venv/bin/5dx stream check /srv/programmes --viewers 50 --network 800
sudo install -m 0644 deploy/systemd/fivedx-stream.service /etc/systemd/system/
sudoedit /etc/systemd/system/fivedx-stream.service              # the folder, the port, with --follow or without
sudo systemctl daemon-reload && sudo systemctl enable --now fivedx-stream
sudo journalctl -u fivedx-stream -n 20                          # the addresses for viewers and for the operator
```

Open TCP port 8080 for the viewers' network. Whether that network carries the viewers is measured
from where they will be: `5dx stream probe http://SHOW-PC:8080/media/NAME --viewers 50`.

### An interactive show (optional)

Seats that play, score and vote, in a game or inside a film ([docs/PLAY.md](docs/PLAY.md)). The
same installation has it; nothing more is installed. Try it on any PC first:

```bash
5dx play example-config --bench -o play.toml && 5dx play run -c play.toml --simulate
```

In the venue the show's `play.toml` names the show service's `controller.toml`, as a live show
does. **A game session uses the platforms and boards itself: stop the show service first**
(`sudo systemctl stop fivedx-motion`), as for a live show. **Questions inside a film** are the
other way round: the show service keeps running and plays the film, the hub runs beside it with
`--no-outputs` (docs/PLAY.md §9). Open TCP and UDP port 47020 for the theatre's network. Phones
open `http://SHOW-PC:47020/`, the operator the address `5dx play run` prints.

### ESP32 and Arduino firmware

Every board is flashed with the firmware of this package (2.0.0). A board that still has a
firmware 1.x is not understood, and does not understand: the packets of both links begin with
other letters now. One source builds every variant - the plain actuator bridge
with PWM outputs; 0–10 V outputs (servo drives, valve amplifiers, positioners), plain valves,
position sensors, a supply / drive-ready input or fewer than six actuators (docs/ACTUATORS.md §4);
RC servos on servo arms (docs/SERVO_ARMS.md, docs/FIRST_TEST.md); an Arduino in place of the
ESP32 (below); and the effects variants for a board that is to drive DMX devices or a bass shaker:

```bash
python3 -m venv ~/venvs/pio && . ~/venvs/pio/bin/activate && pip install platformio   # an environment of its own
cd firmware/esp32-actuator-bridge
# per board: set the platform id, IP address, stroke, park position and pins in include/config.h
pio run -e wt32-eth01                      # platform only (Ethernet, WT32-ETH01)
pio run -e wt32-eth01-dmx                  # platform + a DMX line
pio run -e wt32-eth01-fx                   # no platform: a DMX line + an audio output
pio run -e wt32-eth01-buttons              # platform + two seat buttons (interactive shows); any other
                                           # variant gets buttons with -D FIVEDX_INPUT_COUNT=N
pio run -e wt32-eth01-analog               # 0-10 V outputs, position sensors, ready input (hydraulic,
                                           # servo-pneumatic, analog drives); a seat: -D FIVEDX_AXES=3
pio run -e wt32-eth01-valves               # three pneumatic cylinders on plain valves, pressure switch
pio run -e wt32-eth01 -t upload            # flash over USB
pio device monitor -b 921600
```

Other environments: `olimex-esp32-poe`, `esp32dev-serial`, `esp32dev-wifi`, `esp32dev-wifi-fx`,
`esp32dev-wifi-all` (Wi-Fi: bench tests and effects-only boards), and `esp32dev-serial-servo`,
`esp32dev-wifi-servo` for a small platform on six RC servos ([docs/SERVO_ARMS.md](docs/SERVO_ARMS.md);
a first test from flashing to a playing video: [docs/FIRST_TEST.md](docs/FIRST_TEST.md)). **An Arduino** (UNO, Nano,
Mega 2560, Leonardo, Micro) can take the ESP32's place for such a servo platform on a USB cable:
`uno-servo`, `nano-servo`, `nano-old-servo`, `mega-servo`, `leonardo-servo`, `micro-servo`, and the
address `serial:///dev/ttyACM0?board=arduino` (`5dx controller ports` lists the ports;
[firmware/esp32-actuator-bridge/README.md](firmware/esp32-actuator-bridge/README.md)). Wiring, pins, settings and the
first power-on of a board: [docs/ESP32_EFFECTS_LINK.md](docs/ESP32_EFFECTS_LINK.md); of the
analog outputs, sensors and valves: [docs/ACTUATORS.md](docs/ACTUATORS.md) §4 and §7. **The firmware
has been tested on a PC only — it was not compiled for or run on an ESP32 or an Arduino for this release.**
Tests of the protocol and input/output cores on the PC:
`make -C firmware/esp32-actuator-bridge/test/host`.

### First runs without hardware

1. **Simulated platforms**: `driver = "simulation"` (or `config/platforms/simulation-6dof.toml`).
   Connect to the server and play a programme; the dashboard shows RUNNING, positions and drift.
   To try the real link of a hydraulic, pneumatic or electric platform without it, point its
   profile at a simulated device: `5dx controller modbus-sim`, `udp-sim` or
   `esp32-sim --platform` (docs/ACTUATORS.md §7).
2. **Effects without devices**: on any PC in the effects network run
   `5dx fx monitor -u 1 -u 2` — it prints the DMX that arrives (sACN; `--protocol artnet` for
   Art-Net) while the service, `5dx fx play` or the Editor's LIVE mode sends it.
3. **Dry run of a programme**: `5dx controller play-local programme.motion --platform my-platform.toml`
   (limiter activity and actuator demand) and
   `5dx fx check programme.motion --patch effects/patch.toml` (what the venue's limits do to
   the effects).
4. **A simulated ESP32 board**: `5dx controller esp32-sim --dmx-ports 1 --audio-channels 2`
   answers on this PC like a board with a DMX line and two audio outputs; `5dx fx nodes 127.0.0.1`
   lists it.
5. **The whole chain on one PC** with the Control Server: `integration/run_effects_integration.py`
   (network DMX) and `integration/run_esp32_integration.py` (ESP32 boards).
6. **A live show without a game or hardware**: `5dx live run -c config/live-bench.example.toml --window`
   drives one simulated platform with the built-in demonstration drive; `5dx live sim --format forza`
   plays a game's part for any of the telemetry formats (docs/LIVE.md §1), and
   `integration/run_live_integration.py` runs a whole live show with simulated boards.
7. **Streaming on one PC**: `5dx stream test-video -o test.mp4`, then `5dx stream serve test.mp4`
   and its addresses in two browser windows (docs/STREAMING.md §1).

Then follow docs/CALIBRATION.md for the platforms and docs/EFFECTS_GUIDE.md §7 for the effect devices.

## 5. Tests

```bash
pip install -e ".[dev]"
pytest                                      # includes the desktop application off-screen
make -C firmware/esp32-actuator-bridge/test/host                               # needs g++
python integration/run_effects_integration.py --server /path/to/5dx-server     # needs the Control Server
python integration/run_esp32_integration.py --server /path/to/5dx-server       # ... and g++ for the firmware's own code
python integration/run_live_integration.py --server /path/to/5dx-server        # a live show; the server only for its last step
python integration/run_stream_integration.py --server /path/to/5dx-server      # streaming; its browser part needs Playwright:
                                            #   pip install playwright && playwright install chromium   (or --no-browser)
python integration/run_play_integration.py --server /path/to/5dx-server        # the interactive mode; the server for questions inside a film
```
