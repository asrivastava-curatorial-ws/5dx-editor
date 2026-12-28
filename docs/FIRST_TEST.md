# First test: one ESP32 or Arduino and one small Stewart platform

Flash the board, describe the platform in one file, make a motion file for one video, and press
**Play** on the Editor's Theatre page: the platform moves with the video. A headset is optional and
comes last.

This guide is for a small platform on **six RC servos with horns and rods** (servo arms). A platform
on linear actuators is section 9. Software: 5Dx Editor 6.0.0 on Linux or Windows.

The board is an **ESP32** or an **Arduino** (UNO, Nano, Mega 2560, Leonardo, Micro).
Both work over the USB cable; only the ESP32 can also do networks, effects and other actuators.

> **Not yet run on hardware.** The firmware and the servo kinematics were tested on a PC with
> simulated boards and servos; the Arduino firmware also ran there as a program. Neither firmware
> has been compiled with its real tool chain or run on a board. Your upload in step 3 is the first
> real one: do steps 3 to 5 before the rods are on, and report the terminal's output if a step does
> not do what it says here.

## 1. What you need

- **The platform:** six RC servos (MG996R class), each with a horn, and six rods with a ball joint
  at each end. It carries a model, never a person.
- **The board:** an ESP32 dev board (ESP32-WROOM, PlatformIO board `esp32dev`), or an Arduino UNO,
  Nano, Mega 2560, Leonardo or Micro; and a USB *data* cable.
- **Power for the servos:** 5–6 V, 10 A or more, with a switch you can reach: that switch is your
  emergency stop. Never power the servos from the board.
- **The PC** with 5Dx Editor 6.0.0 (the package for Ubuntu and the source ZIP hold the firmware and the examples).
- **A video:** an MP4 file. Use the final file: a re-encoded copy counts as another video.

## 2. Install the Editor

On Ubuntu 24.04 or later:

```bash
sudo apt install ./5dx-editor_6.0.0_amd64.deb
5dx --version                                  # 6.0.0
cp -r /opt/5dx-editor/share/firmware ~/        # the boards' firmware, to work with
```

The package also lets you use the board's USB port at once. From the source instead:

```bash
unzip 5Dx-Editor-6.0.0.zip && cd 5Dx-Editor
python3 -m venv ~/venvs/fivedx && . ~/venvs/fivedx/bin/activate
pip install ".[studio]"
```

With the AppImage, `./5Dx-Editor-6.0.0-x86_64.AppImage` stands for `5dx` in every command below (INSTALL.md
§2 makes `5dx` a link to it); the firmware is in the source and in Ubuntu's package.

Everything below that is written as a command is also in the window: *Platforms* has the steps 4 and 5 as
buttons (move one actuator, all of them, a pose), and `Ctrl+K` finds the rest.

## 3. Flash the board

PlatformIO gets an environment of its own: it pins its own versions of packages the Control Server
uses too.

```bash
python3 -m venv ~/venvs/pio && ~/venvs/pio/bin/pip install platformio
cd firmware/esp32-actuator-bridge
~/venvs/pio/bin/pio run -e esp32dev-serial-servo -t upload      # an ESP32
~/venvs/pio/bin/pio run -e uno-servo -t upload                  # or an Arduino UNO
```

| Board | Environment |
|---|---|
| ESP32 dev board | `esp32dev-serial-servo` |
| Arduino UNO | `uno-servo` |
| Arduino UNO with a PCA9685 servo shield ("16 x 12-bit PWM & Servo Shield") | `uno-pca9685-servo` |
| Arduino Nano | `nano-servo`; an upload that fails with "not in sync": `nano-old-servo` (older Nanos and most copies) |
| Arduino Mega 2560 | `mega-servo` |
| Arduino Leonardo, Micro | `leonardo-servo`, `micro-servo` |

Each talks to the PC over the USB cable and puts out a servo pulse (50 Hz, 500–2500 µs over 180°)
on six pins. Servos with another pulse: SERVO_ARMS.md §3. On Linux, "permission denied" on
`/dev/ttyUSB0` or `/dev/ttyACM0` means `sudo usermod -aG dialout $USER`, then log out and in.

## 4. Wire it

| From | To |
|---|---|
| ESP32: GPIO 18, 19, 21, 22, 23, 25 | the signal wire (orange or yellow) of servo 1, 2, 3, 4, 5, 6 |
| Arduino: pins 2, 3, 4, 5, 6, 7 | the same six signal wires |
| a PCA9685 servo shield: channels 0, 1, 2, 3, 4, 5 | the plugs of servo 1 … 6, yellow (or orange) wire on the PWM row, brown on GND; the servos' 5–6 V supply on the shield's green V+/GND terminal (then no other wiring) |
| the board's GND | the minus of the servos' supply |
| servos' red and brown (black) wires | plus and minus of the 5–6 V supply |
| the board's USB | the PC |

Servo 1 is the front one just left of the centre line, seen from above; count anticlockwise. Switch
the servos' supply on: every servo goes to the middle of its travel. Now push each horn onto its
servo as level as it will go. Leave the rods off for step 5.

## 5. Describe the platform and try each servo

> **In the Editor, without a terminal:** *Tools ▸ Platform examples and test…*. Choose the example
> nearest to yours (*Six micro servos, Arduino*, *Six micro servos, ESP32* …), **Edit…** and enter your
> measurements, choose the board under **Test** (*A board on a USB cable*: its port and kind), then press
> **1** to **6**: each servo goes up and back. With the rods on: set the sliders, **Move to the pose
> above**. **Use in the Editor** makes programmes for it. What each step should show is in the tables below.

Measure five values (metres and degrees) and let the Editor write the platform's shape:

```bash
cd ../..                               # back in the 5Dx-Editor folder
cp config/platforms/example-rotary-6dof.toml my-platform.toml
5dx controller geometry --rotary --base-radius 0.075 --platform-radius 0.060 \
    --base-pair-angle 35 --platform-pair-angle 20 --horn-length 0.024 --rod-length 0.125
```

| Value | Measure |
|---|---|
| `--base-radius` | centre of the base to a servo shaft |
| `--platform-radius` | centre of the top plate to a rod's upper joint |
| `--base-pair-angle`, `--platform-pair-angle` | the angle between the two shafts (joints) of one pair, seen from the centre |
| `--horn-length` | servo shaft to the rod joint on the horn |
| `--rod-length` | between the centres of the rod's two joints |

Paste the `[geometry]` and `[actuators]` blocks it prints over the ones in `my-platform.toml`. In
`[platform]`, `address` is the board's USB port and its kind:

| Board | Linux | Windows |
|---|---|---|
| ESP32 | `serial:///dev/ttyUSB0?board=esp32` | `serial://COM3?board=esp32` |
| Arduino | `serial:///dev/ttyACM0?board=arduino` | `serial://COM3?board=arduino` |

`5dx controller ports` lists this PC's USB ports with these addresses. An Arduino restarts each
time a program opens its port, so every command below starts 2 s later with one. Then:

```bash
5dx controller ports                                # which port is the board on?
5dx controller check-platform my-platform.toml      # must end with: configuration OK
5dx controller nudge --platform my-platform.toml --actuator 1 --by 15    # servo 1: horn up 15 degrees, and back
```

Run `nudge` for servos 1 to 6, one after the other; the board stays switched on. A servo that does
not turn although `nudge` ends with "back where it was" has no power or no signal (step 4).

| You see | Do |
|---|---|
| another servo moves | swap the signal wires until servo *n* is on the *n*-th pin |
| the horn goes down | flip that servo's entry in `reversed` in `my-platform.toml` |
| a horn is not level at rest | `trim_deg` for that servo: + raises it, − lowers it |

Fit the rods, then try whole poses (metres and radians; each is held for 3 s and left again):

```bash
5dx controller pose --platform my-platform.toml --pose 0,0,0.005,0,0,0 --hold 3    # 5 mm up
5dx controller pose --platform my-platform.toml --pose 0,0,0,0.07,0,0 --hold 3     # roll: right side down
5dx controller pose --platform my-platform.toml --pose 0,0,0,0,0.07,0 --hold 3     # pitch: front down
```

## 6. Make the motion file

In the Editor: *Motion ▸ Platform ▸* **Choose a file…** = `my-platform.toml`, so that the motion is made for it →
*Start ▸* **Open a video…**: the MP4 → on the *Video* page look whether the format is right (flat, 180°, 360°) and
set *Programme number* `1` → **Analyse the video** → **Next** until *Check* → **Export .motion…**. The 3D view shows
your platform with its horns and rods.

![The Editor with the servo platform's profile: horns and rods in the 3D view](images/editor-servo.png)

```bash
5dx extract generate my-video.mp4 --programme-id 1 --profile my-platform.toml -o my-video.motion
```

does the same. The picture's kind (`flat`, `180`, `360`) is guessed from the file - a picture twice
as wide as high is taken for 360; `--projection flat` (or `180`, `360`) says it.

## 7. Play it

In the Editor, *Show ▸ Theatre*:

1. *Motion platforms* ▸ **Add…**: the profile `my-platform.toml`. Leave *Board* at
   *As the profile says* - or choose *On a USB cable*, the port and the kind of board there.
2. **Start the theatre.** The signs *Server* and *Motion* turn green and `PLATFORM-01` shows *Connected*.
3. **Add a video…**: the MP4 and `my-video.motion`. Its code is 1.
4. **Play.** After a 3 s countdown the platform moves with the video's clock; the status line says
   how many devices were ready. **Pause**, **Resume**, **Stop**; **Switch off** when you are done.

![The Theatre page while video 1 plays on PLATFORM-01](images/editor-server.png)

The same in a terminal:

```bash
5dx theatre platform --profile my-platform.toml     # or with: --usb /dev/ttyACM0 --board arduino
5dx theatre up
5dx theatre add my-video.mp4 my-video.motion
5dx theatre play 1
5dx theatre stop
5dx theatre down
```

## 8. Add a headset or a screen (optional)

The picture comes from **5Dx Player 6.0.0**: on a Meta Quest or Pico headset, or on a Windows or
Linux PC for a screen, a projector, a dome or a PC VR headset. The repository's workflow *5Dx Player build* makes
the APKs and the PC programs (`player/BUILDING.md`).

1. Install it. A headset, connected by USB: `adb install -r 5Dx-Player-6.0.0-quest.apk`. A PC: unpack the Windows
   zip or the Linux tar.gz.
2. Start it, in the same network as this PC, open its page **Theatre** and press **Join** beside this theatre. It
   shows four digits.
3. The Editor's Theatre page shows the same digits: press **Let it in**.

Each player then shows as *Connected* and fetches every video by itself; you never copy videos onto
it. **Play** starts the players and the platform together. Flat, 180° and 360° films play in 2D and 3D from MP4
(H.264 or H.265) on all of them (`player/VIDEO_FORMATS.md`). For many players at once, or if a player cannot find
the theatre: **Setup files for the players…** (`player/INSTALL.md`, section 2).

## 9. A platform on linear actuators

Three things differ, and the board is an ESP32 (the Arduino firmware drives RC servos only).
Firmware: `pio run -e esp32dev-serial -t upload`, after setting the stroke, the
park position and the PWM values for your drives in `include/config.h`. Profile: start from
`config/platforms/example-electric-6dof.toml` and `5dx controller geometry` without `--rotary`
(`--neutral-length` = a leg's length at mid-stroke). `nudge --by 5` pushes one leg 5 mm out.
Steps 6 to 8 are the same. Wiring, e-stop input and commissioning: ACTUATORS.md, CALIBRATION.md.

## 10. If it does not work

| You see | Cause and fix |
|---|---|
| `pio run`: compile errors | the firmware's first build with the real tool chain: report the output |
| upload: "Timed out… Connecting" | a charge-only USB cable, or hold the ESP32's BOOT button while "Connecting…" shows |
| upload to a Nano: "not in sync", "programmer is not responding" | the old boot loader: `nano-old-servo` |
| `nudge`: "no reply from the actuator controller" | wrong port in `address` (`5dx controller ports`), the board is not flashed (step 3), or the kind is wrong: an Arduino needs `board=arduino` - without it the PC speaks at the ESP32's speed and at once, and a Mega then stays in its boot loader |
| an Arduino's servos go limp for a moment when a command starts | the board restarts when its port is opened: expected. They come back to the middle, where a platform at rest already is |
| an Arduino's servos hum | its pulses are a few microseconds less steady than an ESP32's; a servo with a wider dead band, or the ESP32 |
| `nudge`: "… is in use by another program" | a serial monitor holds the port, or the theatre is running (**Switch off** first): one program per port |
| `nudge`: "reports a fault and does not move: …" | `CONFIG: …` says what does not fit (the row below). `ESTOP_INPUT`: an e-stop input is set in the firmware and open |
| `nudge`: "did not follow the commands" | the board went as far as its firmware lets it, not where it was sent: `servo_travel_deg` in the profile and `FIVEDX_SERVO_TRAVEL_DEG` in the firmware differ (SERVO_ARMS.md §3) |
| the platform shows `CONFIG: … not a servo build` | the board was flashed with another environment: use `esp32dev-serial-servo` (an Arduino's environments are all servo builds) |
| servos twitch or run to one end | the pulse does not suit them (SERVO_ARMS.md §3), or the supply is too weak |
| the board restarts when the servos move | the supply sags: thicker wires, a stronger supply, a common ground |
| a pose goes the wrong way | a `reversed` entry, or two servos exchanged (step 5) |
| **Add a video** is refused | the message names the check: the `.motion` file was made from another copy of the MP4, or their lengths differ |
| **Play**: "no device is connected" | the motion controller is not running or its board does not answer: the *Says* column and `5dx theatre log controller` tell why |
| the platform plays less than the video asks | the video asks for more than the model can do; the *Check* step and the *Says* column show it |
