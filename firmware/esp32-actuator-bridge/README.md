# Firmware 2.0.0: actuator bridge and effects node (ESP32), servo bridge (Arduino)

One firmware source for the boards of a theatre. An ESP32 can have any of four jobs, chosen when
the firmware is built; an Arduino can have one - six RC servos on a USB cable (below).

**2.0.0 is the firmware of 5Dx Editor.** It does what 1.5.0 did; its settings begin with
`FIVEDX_`, its libraries are `fivedx_link`, `fivedx_io` and `fivedx_fx`, and the packets of both
links begin with other letters (`5DMC`, `5DMS`, `5DFX`). A board with a firmware 1.x and a
program that speaks to 2.0.0 do not understand each other: flash every board.

| Job | Build setting | Link | What it does |
|---|---|---|---|
| **Actuator bridge** | `FIVEDX_HAS_ACTUATORS 1` (default) | motion link 1.1, UDP 47000 or USB serial | receives the positions of one platform's 2 to 6 actuators and puts them out as PWM, as 0–10 V (servo drives, valve amplifiers, positioners) or as on/off valve outputs; reads position sensors and a supply / drive-ready input |
| **DMX line** | `FIVEDX_HAS_DMX 1` | effects link "5DFX" 1.1, UDP 47002 | sends the DMX levels it receives on a DMX512 line (RS-485 driver on a UART pin) |
| **Audio output** | `FIVEDX_HAS_AUDIO 1` | effects link, UDP 47002 | plays the bass / seat-vibration sound it receives through an I2S audio converter into an amplifier |
| **Seat buttons** | `FIVEDX_INPUT_COUNT 1…8` | effects link, UDP 47002 | reads up to eight push buttons, debounces them and reports every change: the buttons of this platform's seat in an interactive show (`5dx play`) |

With only the first job the firmware is the plain actuator bridge and does not open the effects
port. Without it (`FIVEDX_HAS_ACTUATORS 0`) the board is an effects-only node.

**RC servos.** `FIVEDX_RC_SERVO 1` - the environments `esp32dev-serial-servo` and
`esp32dev-wifi-servo` - makes the actuator bridge the board of a small Stewart platform on six RC
servos with horns and rods: a 50 Hz servo pulse (`FIVEDX_SERVO_MIN_US` 500 … `FIVEDX_SERVO_MAX_US` 2500
over `FIVEDX_SERVO_TRAVEL_DEG` 180) on GPIO 18, 19, 21, 22, 23, 25, positions in micro-radians of
servo travel, parked at the middle of the travel, no enable output and no e-stop input unless their
pins are set. The board reports that it is a servo build (STATUS capabilities, bit 8); the show
service refuses a servo profile on any other firmware, and the reverse. `../../docs/SERVO_ARMS.md`.

**A restarted controller.** A program on the PC counts its commands from 1 each time it starts,
and a board that stayed on has seen higher numbers. A command that comes after a silence longer
than the watchdog (`FIVEDX_TIMEOUT_MS`) therefore opens a new session, whatever its number
(`../../docs/ESP32_PROTOCOL.md` §3).

**An Arduino in place of the ESP32.** For a small Stewart platform on six RC servos
an Arduino with an ATmega chip does what `esp32dev-serial-servo` does - and nothing else: no
network, no effects, no sensors, no other kind of actuator.

| Board | Environment | Notes |
|---|---|---|
| UNO (R3 and earlier) | `uno-servo` | |
| Nano (ATmega328P) | `nano-servo`, or `nano-old-servo` | older Nanos and most copies have the old boot loader: an upload that fails with "not in sync" needs `nano-old-servo` |
| Mega 2560 | `mega-servo` | |
| Leonardo, Micro | `leonardo-servo`, `micro-servo` | USB in the chip itself: any speed works, and the board is not restarted when a program opens its port |

```bash
pio run -e uno-servo -t upload
```

* **Source:** `src/main_arduino.cpp` with the values of `include/config_arduino.h`; the link and
  safety core is the ESP32's (`lib/fivedx_link`), the pulses come from the Arduino *Servo* library
  (PlatformIO fetches it).
* **Wiring:** the signal wires of servos 1-6 on pins **2, 3, 4, 5, 6, 7** (`FIVEDX_SERVO_PINS`); the
  servos on their own 5-6 V supply, its minus joined to the Arduino's GND. Never pins 0 and 1 on an
  UNO, Nano or Mega: they are the USB link (the build refuses them).
* **Address** in the profile or the theatre: `serial:///dev/ttyACM0?board=arduino` (Windows:
  `serial://COM3?board=arduino`). `board=arduino` stands for two things an Arduino needs:
  **250000 baud** (exact on a 16 MHz ATmega, where 921600 is impossible) and **2 s of silence**
  after the port is opened. An UNO, Nano or Mega restarts whenever a program opens its port, and
  its boot loader listens first; a Mega's never starts the firmware while bytes keep arriving. A
  Leonardo or Micro does not restart: `...?board=arduino&settle=0` saves the 2 s.
* **Same rules as the ESP32 servo build:** 50 Hz pulse, `FIVEDX_SERVO_MIN_US` 500 ...
  `FIVEDX_SERVO_MAX_US` 2500 over `FIVEDX_SERVO_TRAVEL_DEG` 180 (within 400-2600), positions in
  micro-radians of servo travel, parked in the middle, a STATUS for every command, park after
  200 ms without one. An optional e-stop input (`FIVEDX_ESTOP_PIN`, LOW = active) holds the servos.
* **What differs:** the pulses are made by a timer interrupt and are a few microseconds less
  steady than the ESP32's (a servo may hum where it was silent); the pulse has steps of 1 us
  (0.09 degrees); commands are not checked for their age, because the ceramic resonator of an UNO
  or Mega is up to 0.5 % off; the LED on pin 13 shows the state (on: tracking, slow blink: parked,
  fast blink: fault, a short flash: waiting).
* Other Arduino boards that have the Servo library (UNO R4, Nano Every ...) should need only an
  environment of their own in `platformio.ini`; none has been tried.

> **State.** The safety core of the actuator bridge (`lib/fivedx_link`) and the input /
> output logic (`lib/fivedx_io`) are tested on a PC, like the effects logic (`lib/fivedx_fx`), and
> `src/main.cpp` passes compile checks against stand-in headers that mirror the declarations of
> ESP-IDF 4.4.7 (also compared with 5.1.4) — but **the firmware has not been compiled with the
> ESP32 tool chain and has not run on a board.** Expect to prove pins, the DAC and sensor boards,
> DMX timing and the audio output on your hardware: `../../docs/ACTUATORS.md` §7 and
> `../../docs/ESP32_EFFECTS_LINK.md`, "First power-on of a board".
>
> **The Arduino build** runs on a PC as a program (`test/host/arduino_sim`: `main_arduino.cpp` itself,
> with stand-ins for the Arduino API and the Servo library), where the Motion Controller drives it
> through a pseudo-terminal; and `main_arduino.cpp`, the link core and the Servo library pass a
> compiler's full check for the ATmega328P, ATmega2560 and ATmega32U4 (clang's AVR target: 16-bit
> `int`) against the headers of the Arduino AVR core 1.8.6 and 1.8.8 and avr-libc 2.0.0. It **has
> not been compiled with avr-gcc, linked or run on a board**: its size in flash, its use of RAM (by
> count about 0.9 KB of an UNO's 2 KB) and the servo timing are for your first upload to show.

## Actuator bridge

It implements the binary link protocol 1.1 (`../../docs/ESP32_PROTOCOL.md`): it receives COMMAND
packets (UDP over Ethernet, or COBS-framed USB serial), checks version, platform id, CRC, sequence
(loss/duplicates), age (stale packets) and the number of actuators, slew-limits the stroke targets,
drives the outputs, and returns a STATUS packet for every accepted command. If no valid command
arrives for `FIVEDX_TIMEOUT_MS` (200 ms) it latches a timeout fault and ramps every actuator to the
park position at `FIVEDX_PARK_SPEED_UM_S`. A latched fault is cleared only by a FAULT_RESET command.

What it drives is chosen in `include/config.h` (`../../docs/ACTUATORS.md` §4):

| Setting | Output | For |
|---|---|---|
| `FIVEDX_AXES 2…6` | | the number of actuators (a hexapod 6; seats 3 or 2) |
| `FIVEDX_OUTPUT_PWM` (default) | one PWM pin per actuator | RC-style servos, drives with a PWM / pulse input |
| `FIVEDX_OUTPUT_DAC 1` | 0–10 V on GP8403 boards (I2C, two channels each) | servo drives, proportional / servo valve amplifiers and servo-pneumatic positioners with a 0–10 V position input (±10 V and 4–20 mA through the amplifier's own input card or a converter) |
| `FIVEDX_OUTPUT_VALVES 1` | one switched pin per cylinder (through a valve driver) | pneumatic cylinders on plain 5/2 or 5/3 valves: extend or retract; the PC switches them with hysteresis and dwell times |
| `FIVEDX_FEEDBACK 1` | ADS1115 boards (I2C, four inputs each) | position sensors (0–10 V through a divider, or 4–20 mA through 150 Ω): the board reports the measured positions, the PC compares them with the commands and parks on a following error; a sensor out of range is a fault |
| `FIVEDX_READY_PIN` | a digital input | a pressure switch, a hydraulic power unit's "ready" or a drive's "ready" contact: losing it while running parks the platform |

The board says in every STATUS packet how many actuators it drives, what kind of output it has
and whether it measures positions; the show service refuses to run a profile that does not fit.

## Effects node

It implements the effects link (`../../docs/ESP32_EFFECTS_LINK.md` §5): it tells the show service
what it has, keeps a DMX frame that the service updates 40 times a second and sends it on the line
continuously, and plays a numbered stream of 16-bit sound through a buffer that absorbs network
jitter and the difference between the PC's and the board's clocks. One second without DMX data
and the line is dark; an empty sound buffer is silence; while the board's emergency-stop input is
active the line is dark and the sound off, whatever arrives. All limits of the effects (how long,
how often) are applied by the show service on the PC, not here.

## Files

| Path | Content |
|---|---|
| `include/config_local.h` | not in the package: your own Wi-Fi name, password and address, left out by git; `config.h` reads it when it is there |
| `include/config.h` | per-board settings of an ESP32: what the board has, platform id, network, stroke, park position, speeds, time-outs, pins |
| `src/main.cpp` | ESP32: Arduino glue - Ethernet / Wi-Fi / serial, PWM, DAC or valve outputs, sensors, ready, enable and emergency-stop pins, 1 kHz motion update; the effects task (UDP, DMX through UART1) and the audio task (I2S) on the other processor core |
| `include/config_arduino.h`, `src/main_arduino.cpp` | an Arduino (ATmega): platform id, servo pins and pulses; USB serial, six servo pulses, 250 Hz motion update |
| `lib/fivedx_link/` | motion link: portable protocol and safety core (no Arduino dependency; on an ATmega its CRC table has 16 entries in flash instead of 256 in RAM) |
| `lib/fivedx_io/` | output and sensor arithmetic: PWM duty, DAC codes and registers, valve states, ADS1115 set-up, sensor scaling and range watch, ready-input debounce (no Arduino dependency) |
| `lib/fivedx_fx/` | effects node: packets, DMX frame, sound buffer, time-outs (no Arduino dependency) |
| `test/vectors.txt`, `test/fx_vectors.txt` | test vectors shared with the Python side (`5dx controller test-vectors`, `5dx fx test-vectors`) |
| `test/host/` | tests on the PC: `make` runs the unit tests of the three cores (1027 checks of the link core, twice: with each size of CRC table; 182 and 48 checks), compile checks of `main.cpp` in 27 build variants and of `main_arduino.cpp` in 6, 15 + 9 builds that must fail (a pin used twice, two output kinds, too many buttons or actuators, a servo on the USB link's pins), and builds `fxnode_sim`, the effects node behind a UDP socket on the PC. `make arduino_sim` builds the Arduino firmware as a program whose USB port is a pseudo-terminal (Linux): it restarts when its port is opened, as the boards do |
| `platformio.ini` | build environments (table in `../../docs/ESP32_EFFECTS_LINK.md` §3) |

Build, flash and test: `../../INSTALL.md` §4, *ESP32 firmware*. Wiring of the actuator outputs and
the emergency-stop input: `../../docs/ESP32_PROTOCOL.md` §5; of the DAC, sensor and valve boards and
the ready input: `../../docs/ACTUATORS.md` §4. Wiring of the DMX line and the audio
converter, pins, settings: `../../docs/ESP32_EFFECTS_LINK.md` §2 and §3.

The emergency-stop input only *reports* the state of the hardware safety chain: it freezes the
motion setpoints and blanks the effects outputs. It is not part of the emergency-stop circuit,
which must cut actuator power and the power of effect devices in hardware.
