# Platform Profiles

> **Names.** "Motion Controller" below is the show service of 5Dx Editor (`5dx controller …`),
> "Motion Extractor" its motion extraction (the Editor and `5dx extract …`). The commands
> `5dx-motion` and `5dx-extract` used in the examples are `5dx controller` and `5dx extract`.

A platform profile describes one type of motion platform: geometry, actuators, motion limits and
calibration. It is **the same TOML file** the Motion Controller uses to drive the platform (its full
reference is PLATFORM_CONFIGURATION.md in the Motion Controller package). The Motion Extractor uses
it to fit the generated motion to the platform and to validate it before export.

Rule: content for a theatre is generated and validated with the profile of **that theatre's
platforms**. Ask the motion technician for the file; do not edit limits to make content pass.

## What the extractor uses

| Profile section | Used for |
|---|---|
| `[platform]` `name` | shown in the GUI and stored in the validation record |
| `[geometry]` | inverse kinematics: actuator lengths for the workspace check and the 3D preview |
| `[actuators]` `min_length`, `max_length`, `soft_margin` | usable stroke (extension/compression limits) |
| `[actuators]` `max_velocity`, `max_acceleration` | actuator velocity/acceleration limits |
| `[limits.position/velocity/acceleration/jerk]` | per-axis limits for surge, sway, heave (m …) and roll, pitch, yaw (rad …) |
| `[calibration]` `neutral_pose`, `zero_offsets` | neutral reference for the workspace check |
| `[geometry]` `dof` | the axes the platform moves: motion on the others is removed and the validation says so |
| `[platform]` `actuator`, `control`, `driver`, `address`, `link_*`, `[motion]`, `[onoff]`, `[supervision]`, `[modbus]`, `[udp]` | ignored by the extractor (runtime settings) |

The profile is checked when it is loaded (same rules as the Motion Controller: positive limits,
`min < 0 < max` position ranges, reachable single-axis limits, neutral and park poses inside the
stroke; electric, hydraulic and pneumatic platforms alike, with 2 to 6 actuators: ACTUATORS.md).

## Margins

The extractor deliberately stays below the profile's limits (settings `constraints`):

| Setting | Default | Meaning |
|---|---|---|
| `position_margin` | 0.92 | per-axis position compressed into 92 % of each limit |
| `derivative_margin` | 0.85 | velocity, acceleration and jerk kept below 85 % of each limit |
| `actuator_margin` | 0.85 | actuator velocity/acceleration below 85 % |
| `bandwidth_hz` | 6.0 | motion low-passed to the platform bandwidth |

Validation then checks against 100 % of the limits. The margins leave room for the Motion
Controller's blends and run-time limiter, so a validated file is normally played without any
run-time limiting.

## Traceability

The SHA-256 of the profile file is written into the `.motion` header (`validation.profile_sha256`)
together with its name. The Motion Controller reports the SHA-256 of the profile each platform runs
(`profile.profile_sha256` in its STATUS, visible in the dashboard device details). If the platform profile changes, re-validate all content:

```bash
for f in content/*.motion; do 5dx-extract validate "$f" --profile my-hexapod.toml || echo "REVALIDATE: $f"; done
```

and regenerate the files that fail.

## The examples

The program contains ready-made profiles to test with: servo models for the table, seats, racing rigs,
hexapods, hydraulic and pneumatic platforms, valves that are only open or closed, and platforms
without any hardware. **In the Editor: Show ▸ Platforms** (`Ctrl+Shift+P`) shows
each one in 3D, moves it — simulated, or on a real board — and takes it into the Editor
(USER_GUIDE.md, "Platforms: examples and test"). On the command line, `5dx extract profiles` lists
them; in the source they are in `src/fivedx_extractor/profiles/`.

Every value in them is an **example**, not the data of a real platform: measure yours, change the
values, check them, and only then let it move. The comment at the top of each file says what it is,
which board and firmware it needs and how it is wired. Every example has been checked with a
programme made for it, and moved through its own driver against a simulated board, a simulated
Modbus or UDP device, or the Arduino firmware compiled for a PC. None of them has been run on the
real machine it describes.

### Servo models for the table

| Platform | File | Actuators and axes | Board |
|---|---|---|---|
| Small servo hexapod | `example-rotary-6dof.toml` | 6 servos: all six axes | ESP32, USB |
| Two micro servos: roll, pitch | `servo-2dof-micro-arduino.toml` | 2 servos: roll, pitch | Arduino, USB |
| Three micro servos: up/down, tilt | `servo-3dof-micro-arduino.toml` | 3 servos: heave, roll, pitch | Arduino, USB |
| Six servos that turn 120 degrees | `servo-6dof-120deg-arduino.toml` | 6 servos: all six axes | Arduino, USB |
| Six servos that turn 270 degrees | `servo-6dof-270deg-esp32-usb.toml` | 6 servos: all six axes | ESP32, USB |
| Six RC linear servos, 50 mm | `servo-6dof-linear-arduino.toml` | 6 actuators: all six axes | Arduino, USB |
| Six servos, long horns | `servo-6dof-long-horns-arduino.toml` | 6 servos: all six axes | Arduino, USB |
| Six micro servos, Arduino | `servo-6dof-micro-arduino.toml` | 6 servos: all six axes | Arduino, USB |
| Six micro servos, ESP32 | `servo-6dof-micro-esp32-usb.toml` | 6 servos: all six axes | ESP32, USB |
| Six micro servos, ESP32 Wi-Fi | `servo-6dof-micro-esp32-wifi.toml` | 6 servos: all six axes | ESP32, network |
| Six micro servos, servo shield | `servo-6dof-micro-shield.toml` | 6 servos: all six axes | Arduino, USB |
| Six standard servos, Arduino Mega | `servo-6dof-standard-arduino.toml` | 6 servos: all six axes | Arduino, USB |
| Six standard servos, Nano copy | `servo-6dof-standard-nano.toml` | 6 servos: all six axes | Arduino, USB |
| Six strong servos, 25-35 kg cm | `servo-6dof-strong-esp32-usb.toml` | 6 servos: all six axes | ESP32, USB |

### Electric

| Platform | File | Actuators and axes | Board |
|---|---|---|---|
| One seat, six motors with cranks | `crank-6dof-one-seat-modbus.toml` | 6 servos: all six axes | Modbus TCP |
| One seat, six cranks | `crank-6dof-one-seat-udp.toml` | 6 servos: all six axes | UDP controller |
| One seat, two actuators | `electric-2dof-seat-esp32.toml` | 2 actuators: roll, pitch | ESP32, network |
| Bench for four, three actuators | `electric-3dof-bench-modbus.toml` | 3 actuators: heave, roll, pitch | Modbus TCP |
| One seat, three actuators | `electric-3dof-seat-esp32.toml` | 3 actuators: heave, roll, pitch | ESP32, network |
| Racing rig, four corners | `electric-4corner-rig-esp32.toml` | 4 actuators: heave, roll, pitch | ESP32, network |
| Racing rig, sliding rear end | `electric-4dof-rig-traction-udp.toml` | 5 actuators: heave, roll, pitch, yaw | UDP controller |
| Desktop hexapod, 100 mm | `electric-6dof-desktop-esp32.toml` | 6 actuators: all six axes | ESP32, network |
| Four seats, 400 mm | `electric-6dof-four-seats-modbus.toml` | 6 actuators: all six axes | Modbus TCP |
| Simulator base, 600 mm | `electric-6dof-long-stroke-udp.toml` | 6 actuators: all six axes | UDP controller |
| One-seat hexapod, 150 mm | `electric-6dof-one-seat-esp32.toml` | 6 actuators: all six axes | ESP32, network |
| Bought base that takes a pose | `electric-6dof-pose-udp.toml` | 6 actuators: all six axes | UDP controller |
| Two seats with buttons, 200 mm | `electric-6dof-two-seats-buttons.toml` | 6 actuators: all six axes | ESP32, network |
| Example electric 2-DOF seat | `example-electric-2dof.toml` | 2 actuators: roll, pitch | UDP controller |
| Example electric hexapod | `example-electric-6dof.toml` | 6 actuators: all six axes | ESP32, network |

### Hydraulic

| Platform | File | Actuators and axes | Board |
|---|---|---|---|
| Example hydraulic hexapod | `example-hydraulic-6dof.toml` | 6 cylinders: all six axes | Modbus TCP |
| Rocking floor, two cylinders | `hydraulic-2dof-rocker-modbus.toml` | 2 cylinders: roll, pitch | Modbus TCP |
| Theatre floor, 12 seats | `hydraulic-3dof-theatre-12-seats.toml` | 3 cylinders: heave, roll, pitch | Modbus TCP |
| Four seats, six cylinders | `hydraulic-6dof-esp32.toml` | 6 cylinders: all six axes | ESP32, network |
| Ride capsule, 800 mm | `hydraulic-6dof-ride-udp.toml` | 6 cylinders: all six axes | UDP controller |

### Pneumatic

| Platform | File | Actuators and axes | Board |
|---|---|---|---|
| Example pneumatic 3-DOF seat | `example-pneumatic-3dof.toml` | 3 cylinders: heave, roll, pitch | ESP32, network |
| Example on/off pneumatic seat | `example-pneumatic-onoff-3dof.toml` | 3 cylinders: heave, roll, pitch, on/off valves | ESP32, network |
| One seat, two cylinders | `pneumatic-2dof-seat-esp32.toml` | 2 cylinders: roll, pitch | ESP32, network |
| Capsule, six cylinders | `pneumatic-6dof-capsule-modbus.toml` | 6 cylinders: all six axes | Modbus TCP |
| Cinema seat, two valves | `pneumatic-onoff-2dof-seat-esp32.toml` | 2 cylinders: roll, pitch, on/off valves | ESP32, network |
| Cinema seat, three valves | `pneumatic-onoff-3dof-seat-udp.toml` | 3 cylinders: heave, roll, pitch, on/off valves | UDP controller |
| Row of cinema seats, four valves | `pneumatic-onoff-4corner-row-modbus.toml` | 4 cylinders: heave, roll, pitch, on/off valves | Modbus TCP |

### Simulated, no hardware

| Platform | File | Actuators and axes | Board |
|---|---|---|---|
| Six micro servos, simulated | `servo-6dof-micro-simulated.toml` | 6 servos: all six axes | simulated |
| Seat, two actuators, simulated | `simulation-2dof-seat.toml` | 2 actuators: roll, pitch | simulated |
| Seat, three actuators, simulated | `simulation-3dof-seat.toml` | 3 actuators: heave, roll, pitch | simulated |
| Simulated hexapod (testing only) | `simulation-6dof.toml` | 6 actuators: all six axes | simulated |
| Hydraulic hexapod, simulated | `simulation-hydraulic-6dof.toml` | 6 cylinders: all six axes | simulated |
| Cinema seat on valves, simulated | `simulation-pneumatic-onoff-seat.toml` | 3 cylinders: heave, roll, pitch, on/off valves | simulated |

## Making a profile for a new platform

Start from the example that is nearest to yours (**Save a copy…** on the Platforms page), or let the
geometry be worked out from your measurements: **Tools ▸ Motion platform ▸ Work out the geometry from
your measurements…**, on the command line:

```bash
5dx-motion geometry --base-radius 0.75 --platform-radius 0.55 --base-pair-angle 20 \
    --platform-pair-angle 20 --neutral-length 0.80 --rotation-centre 0,0,0.60   # ideal geometry
5dx-motion geometry --legs 3 --base-radius 0.45 --neutral-length 0.50      # or a seat on 3 (or 2) actuators
5dx-motion check-platform my-hexapod.toml                                   # validate, show reach
```

then corrects the geometry with measurements during commissioning (Motion Controller CALIBRATION.md).
