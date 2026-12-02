# ESP32 Link Protocol 1.1 and Actuator Bridge

> **Names.** "Motion Controller" below is the show service of 5Dx Editor (`5dx controller …`),
> "Motion Extractor" its motion extraction (the Editor and `5dx extract …`). The commands
> `5dx-motion` and `5dx-extract` used in the examples are `5dx controller` and `5dx extract`.

The binary protocol between the Motion Controller (`Esp32Driver`, `fivedx_motion/esp32_protocol.py`)
and the ESP32 actuator bridge of one platform (`firmware/esp32-actuator-bridge`, core in
`lib/fivedx_link`). Both implementations are tested against the same vectors
(`firmware/esp32-actuator-bridge/test/vectors.txt`, regenerate with `5dx-motion test-vectors`).

Electric, hydraulic and pneumatic actuators all use this link when an ESP32 board drives them; which
board settings and which profile keys go with which actuator: [ACTUATORS.md](ACTUATORS.md). Devices
with Modbus TCP or a UDP format of their own are driven without an ESP32 (same document).

This document is about the **motion link** (UDP port 47000), version 1.1 (§7). DMX
devices and bass shakers on the same or on another ESP32 use a second, separate link on UDP port
47002: [ESP32_EFFECTS_LINK.md](ESP32_EFFECTS_LINK.md). A board with the motion-only firmware never
sees that link's packets.

## 1. Transport

| Link | Framing | Default |
|---|---|---|
| Ethernet (recommended) | one packet per UDP datagram | bridge listens on UDP **47000**; replies to the sender's address/port |
| USB serial | COBS-encoded packet followed by a `0x00` delimiter | ESP32: 921600 baud, 8N1; an Arduino: 250000 baud |
| Wi-Fi | as Ethernet | bench tests only (latency jitter unsuitable for passenger rides) |

Controller address syntax (platform profile `address`): `udp://192.168.10.101:47000`,
`serial:///dev/ttyUSB0?board=esp32`, `serial://COM3?board=arduino`. `board` gives the speed and
the silence after the port is opened (esp32, the default: 921600 baud, none; arduino: 250000 baud,
2 s); `baud=` and `settle=` (seconds) say otherwise. Without `board`, as in
`serial:///dev/ttyUSB0?baud=921600`, the board is an ESP32.

## 2. Packets

All integers little-endian. Every packet ends with a **CRC-32** (IEEE 802.3 polynomial, as
`zlib.crc32`) over all preceding bytes.

### COMMAND (controller → bridge), 52 bytes

| Offset | Type | Field |
|---|---|---|
| 0 | 4 bytes | magic `"5DMC"` |
| 4 | u8 | version major = 1 |
| 5 | u8 | version minor = 1 |
| 6 | u8 | type = 1 |
| 7 | u8 | platform id (1–250) — must equal the bridge's `FIVEDX_PLATFORM_ID` |
| 8 | u32 | sequence number (+1 per command) |
| 12 | u64 | timestamp, controller master clock in microseconds |
| 20 | u8 | command state: 0 IDLE, 1 RUN, 2 HOLD, 3 PARK, 4 FAULT_RESET |
| 21 | u8 | flags: bit 0 = targets valid; bits 4–6 = number of actuators the controller drives (2–6; 0 = six) |
| 22 | u16 | reserved (0) |
| 24 | 6 × i32 | actuator stroke targets, micrometres from the fully retracted end; the first *n* are used, the rest 0 |
| 48 | u32 | CRC-32 |

### STATUS (bridge → controller), 72 bytes

| Offset | Type | Field |
|---|---|---|
| 0 | 4 bytes | magic `"5DMS"` |
| 4, 5 | u8, u8 | version major/minor |
| 6 | u8 | type = 2 |
| 7 | u8 | platform id |
| 8 | u32 | last accepted sequence number |
| 12 | u64 | timestamp of that command (echo → round-trip time) |
| 20 | u32 | uptime (ms) |
| 24 | u8 | device state: 0 BOOT, 1 IDLE, 2 RUNNING, 3 HOLD, 4 PARKING, 5 PARKED, 6 FAULT |
| 25 | u8 | fault flags (latched): 1 TIMEOUT, 2 INVALID_BURST, 4 STALE, 8 OUTPUT, 16 ESTOP, 32 CONFIG, 64 FEEDBACK (a position sensor out of range), 128 SUPPLY (the supply / drive-ready input dropped while running); FEEDBACK and SUPPLY also set OUTPUT |
| 26 | u16 | capabilities: bits 0–3 number of actuators, bit 4 positions are measured, bits 5–6 output 0 PWM / 1 DAC 0–10 V / 2 valves, bit 7 a supply / drive-ready input is fitted, bit 8 servo arms: every position of this link is micro-radians of servo travel instead of µm |
| 28 | 6 × i32 | actuator positions (µm; µrad with bit 8): measured by the sensors with bit 4 set, else the commanded output |
| 52 | u32 | packets received |
| 56 | u16 × 6 | lost, duplicate, invalid, stale, timeouts, reserved |
| 68 | u32 | CRC-32 |

Example: a RUN command for a seat on three actuators (flags = 0x31: targets valid, three
actuators) for platform 1, sequence 7, timestamp 1 700 000 000 123 456 µs, three targets of
150 000 µm (150 mm) encodes to these 52 bytes:

```
35 44 4d 43 01 01 01 01 07 00 00 00 40 22 20 18 24 0a 06 00 01 31 00 00
f0 49 02 00 f0 49 02 00 f0 49 02 00 00 00 00 00 00 00 00 00 00 00 00 00 f6 c7 96 cd
```

## 3. Behaviour of the bridge

**Validation of every packet** — a packet is *invalid* (counted, ignored) if its length, magic,
version major, type or CRC is wrong, or the platform id is not this bridge's. 20 invalid packets
within one second latch `INVALID_BURST`.

**Duplicates and loss** — sequence numbers must increase; a repeated or older number is a
*duplicate* (ignored); a gap increments *lost*.

**A new session** — when no command has been accepted for longer than the watchdog time, the
next command opens a new session, whatever its number. A controller program that is started
again counts from 1 while the bridge stayed switched on: `nudge` six times, then the show
service.

**Stale packets** — the bridge learns the controller's time base from the packets with the
shortest transit (largest timestamp − local time). A packet older than `FIVEDX_STALE_MS` (100 ms)
than that estimate is *stale* and ignored (five stale packets in a row re-learn the time base, e.g.
after a controller restart). `FIVEDX_STALE_MS 0` switches the check off: the Arduino
build does, because an UNO's or Mega's ceramic resonator is up to 0.5 % off - every command would
look a little older than the one before, and five would be dropped every 20 s or so.

**Watchdog** — while IDLE/RUNNING/HOLD, if no valid command arrives for `FIVEDX_TIMEOUT_MS` (200 ms),
the bridge latches `TIMEOUT` and **parks**: every output ramps to its park position at
`FIVEDX_PARK_SPEED_UM_S` (default 60 mm/s). Drives stay enabled while parking (controlled return).

**Command states**

| State | Bridge action |
|---|---|
| IDLE | hold the current outputs, state IDLE |
| RUN (+ targets valid) | track the targets, clamped to `[0, stroke]` and slew-limited to `FIVEDX_MAX_SPEED_UM_S` (a second, independent speed limit behind the controller's) |
| HOLD | freeze at the current outputs |
| PARK | ramp to the park position (PARKING → PARKED) |
| FAULT_RESET | clear latched faults (not while the E-stop input is active), state IDLE, outputs held |

While a fault is latched only FAULT_RESET is accepted.

**E-stop input** (`FIVEDX_ESTOP_PIN`, active LOW with pull-up): when active the bridge enters FAULT
with `ESTOP`, freezes its setpoints and drops the drive-enable output. This input *monitors* the
hardware safety chain; it is not the emergency stop. The E-stop circuit must remove actuator power
in hardware, independently of the ESP32 (README.md, safety section). With the pull-up a broken
monitoring wire reads "not active" — another reason why this input is informational only.

**Number of actuators** — a command for another number of actuators than the bridge's
`FIVEDX_AXES` (count 0 counts as six) latches `CONFIG`: a profile and a board that do not fit never
move anything.

**Inputs** (`FIVEDX_FEEDBACK`, `FIVEDX_READY_PIN`) — a position sensor that reads
outside its valid range latches `FEEDBACK`; the supply / drive-ready input dropping while RUNNING
or in HOLD latches `SUPPLY` (a hydraulic power unit or compressor that stops is not a reason to
fault a parked platform). Both park the platform.

**Valve outputs** (`FIVEDX_OUTPUT_VALVES`) — a target of at least half the stroke switches the
cylinder's valve to extend, below it to retract, at once: the controller keeps the switching
hysteresis and dwell times (ACTUATORS.md §3). Parking switches every valve to its park side.

**Replies** — a STATUS for every accepted command, plus a keep-alive STATUS every 100 ms, to the
controller whose command was accepted last (UDP: its address and port; a serial build: the port,
also while no program has it open). A packet that is refused gets no answer of its own.

## 4. Behaviour of the controller (Esp32Driver)

* Sends one COMMAND per control period (100 Hz default): RUN with the six stroke targets in
  normal operation, PARK while the platform is in FAULT, FAULT_RESET for a few periods when an
  operator STOP/SYNC ALL (or `fault_recovery = "auto"`) clears a fault, IDLE before the link is up.
* At start it waits for the first STATUS and computes the platform pose from the reported
  positions (forward kinematics), so motion always starts from where the platform really is.
* On a serial port with `board=arduino` it sends nothing for the first 2 s after opening the port and
  drops what arrives: an UNO, Nano or Mega restarts when its port is opened, and its boot
  loader must not hear a command - a Mega's never starts the firmware while bytes keep arriving.
  The time allowed for the first STATUS (3 s; the commissioning commands 5 s) is longer by that.
* The link is *lost* when no valid STATUS arrives for the profile's `link_timeout_ms` (250 ms).
  Link loss or any fault flag reported by the bridge puts the platform into FAULT: the programme
  stops, the controller commands PARK, the fault is reported to the Control Server (state ERROR
  with the reason). Recovery is manual by default (operator STOP or SYNC ALL), or automatic after
  2 s of healthy link with `fault_recovery = "auto"`.
* A bridge that stayed on while the controller was started again has parked itself and holds
  `TIMEOUT`. The controller resets a fault it finds at start - FAULT_RESET until the bridge answers
  without a fault, at least 3 and at most 30 control periods - and reports only a fault that stays
  (an open E-stop input, `CONFIG`). The commissioning commands `nudge` and `pose` do the same, and
  say so when the bridge does not follow them.
* If a STATUS shows a command number ahead of the controller's own (a bridge that kept running
  still reports the number of the program before), the controller goes on from that number
  (`sequence_resyncs` in the link's counters). It does so only until the bridge has accepted one
  of its commands: two controllers on one bridge do not outbid each other.
* A serial port is opened for this program alone: a second program on the same port is refused
  ("in use by another program") instead of taking half of the bridge's answers away.
* Round-trip time from the echoed timestamp, and the bridge's counters, are reported in the
  platform's STATUS (`link`) and on the dashboard.
* It sends the profile's number of actuators in the flags and compares the bridge's capabilities
  with the profile: another number of actuators, or valves where the profile asks for positions (or
  the other way round), is a fault ("CONFIG: the board drives 6 actuators, the profile has 3").
  A STATUS without capabilities (0) is not checked.
* With measured positions (capabilities bit 4) it supervises the following error: an actuator
  that stays further from its recent commands than the profile allows is a fault, and the platform
  parks (ACTUATORS.md §5).

## 5. Bridge hardware and wiring (reference design)

| Signal | Default pin (config.h) | Notes |
|---|---|---|
| 6 × position setpoint | GPIO 2, 4, 12, 14, 15, 32 (`FIVEDX_OUTPUT_PINS`) | PWM 1 kHz, 14 bit; 10 %…90 % duty = 0…full stroke (`FIVEDX_PWM_DUTY_MIN/MAX`). Feed each servo drive's position input through an RC filter / isolated PWM-to-analog converter as the drive requires |
| 0–10 V set-points, sensors | I2C on GPIO 14 (SDA), 15 (SCL) | with `FIVEDX_OUTPUT_DAC` / `FIVEDX_FEEDBACK`: GP8403 and ADS1115 boards (ACTUATORS.md §4) |
| Valve outputs | the first `FIVEDX_AXES` pins of `FIVEDX_OUTPUT_PINS` | with `FIVEDX_OUTPUT_VALVES`, through a valve driver (ACTUATORS.md §4) |
| Supply / drive ready | `FIVEDX_READY_PIN` (e.g. GPIO 39) | pressure switch, power unit "ready", drive "ready"; input-only pins need an external pull-up |
| Drive enable | GPIO 33 (`FIVEDX_ENABLE_PIN`) | HIGH = enabled; LOW at boot, on E-stop and on output faults |
| E-stop monitor | GPIO 35 (`FIVEDX_ESTOP_PIN`) | input-only pin; LOW = safety chain open. Use a voltage-free auxiliary contact of the safety relay |
| Ethernet | LAN8720 PHY (WT32-ETH01 / Olimex ESP32-POE) | static IP `FIVEDX_IP`, port 47000 |
| USB serial | on-board USB-UART | 921600 baud |

Devices with Modbus TCP are driven by the show service directly (`driver = "modbus_tcp"`,
ACTUATORS.md); drives that take step/direction or CAN set-points need a different output stage in
`src/main.cpp` (`writeOutputs()`); the link protocol does not change. The drives must have their
own position, velocity and current limits and safe-torque-off wired to the E-stop chain.

## 6. Network setup

* One static IP per bridge (e.g. `192.168.10.101` … `.120`), configured in `include/config.h`
  (`FIVEDX_IP`, `FIVEDX_GATEWAY`, `FIVEDX_SUBNET`), the same address in the platform profile.
* Wired Ethernet only, through a managed switch; keep the motion segment free of bulk traffic
  (VLAN or separate switch). Expected RTT on a quiet LAN: < 2 ms.
* The bridge accepts commands from any source address that sends valid packets for its platform
  id; isolate the motion network from guest/visitor networks.

## 7. Versioning

Packets carry major/minor version bytes. A bridge rejects (counts as invalid) packets whose major
version differs; minor versions may only add meaning to reserved fields.

**1.1** is the version of this document. What it added to 1.0 - the number of actuators (COMMAND
flags bits 4–6), the capabilities (STATUS offset 26) and the faults FEEDBACK and SUPPLY - may be
missing in a packet: a command with count 0 means six actuators, FEEDBACK and SUPPLY also show
as OUTPUT, and a STATUS without capabilities is not checked (§4). Nothing in this package sends
such packets.

**Servo arms** use the same packets: a
board built with `FIVEDX_RC_SERVO` sets capability bit 8 and counts every position in micro-radians
of servo travel (0 = its shortest pulse). The show service compares the bit with the profile
(`[actuators] type = "rotary"`): a difference is the fault `CONFIG`, and nothing moves
([SERVO_ARMS.md](SERVO_ARMS.md)).

**An Arduino as the bridge**: the same packets over USB serial at 250000 baud, from a servo build
for ATmega boards (capability bit 8, six RC servos;
`firmware/esp32-actuator-bridge/src/main_arduino.cpp`). The link core is the ESP32's, with its CRC
table in 64 bytes of flash instead of 1 KB of RAM, and without the check for stale packets (§3).

**The first four bytes.** Since firmware 2.0.0 the packets begin with `5DMC` and `5DMS`. Firmware
1.x and the programs that spoke to it used other letters there, with the same content after
them; a packet with the other letters is counted as invalid. The two therefore do not understand
each other: every board is flashed with the firmware of this package.
