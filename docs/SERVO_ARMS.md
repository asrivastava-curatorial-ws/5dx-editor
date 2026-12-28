# Platforms on Servo Arms

A small Stewart platform usually stands on six RC servos: each servo turns a **horn**, and a **rod**
with a ball joint at each end joins the horn's tip to the top plate. The Editor and the show
service drive such a platform as they drive one on linear actuators: the same `.motion` files,
the same limits, the same links to an ESP32 - or to an Arduino on a USB cable (§3).

A platform on servo arms is a demonstration model. It carries a model, never a person.

![The Editor with a servo-arm profile: the 3D view draws the horns and the rods; the horns' angles stand below it](images/editor-servo.png)

## 1. What changes, and what does not

| | Linear actuators | Servo arms |
|---|---|---|
| `[actuators]` in the profile | `min_length`, `max_length` … (metres) | `type = "rotary"`, horn and rod lengths, horn directions, angles (degrees) |
| what the show service sends an actuator | a stroke in micrometres | the servo's travel in micro-radians (0 = its shortest pulse) |
| firmware | ESP32: `wt32-eth01`, `esp32dev-serial`, … | the `-servo` environments (ESP32: `FIVEDX_RC_SERVO=1`; every Arduino environment): a 50 Hz servo pulse on each output |
| parked | at `FIVEDX_PARK_UM` | at the middle of the servos' travel: horns level |
| measured positions, following error | if the board has sensors | none: an RC servo reports nothing |

Everything else is the same: `.motion` files, the platform's limits, `check-platform`, the 3D view
and the validation table of the Editor (which then show horn angles and servo speed in degrees).
The board says which kind of firmware it runs; a servo profile on a board that is not a servo build
(or the other way round) is a fault (`CONFIG: …`) and the platform does not move.

## 2. The profile

Start from the example nearest to yours: there are fourteen with servos - micro, standard and strong
ones, 120, 180 and 270 degrees, two, three or six of them, on an Arduino, a servo shield or an ESP32
([PLATFORM_PROFILES.md](PLATFORM_PROFILES.md#servo-models-for-the-table); in the Editor *Tools ▸
Platform examples and test…*, which also moves them). `[geometry]` and `[actuators]` are printed for
your platform from five measurements (metres and degrees):

```bash
5dx controller geometry --rotary --base-radius 0.075 --platform-radius 0.060 \
    --base-pair-angle 35 --platform-pair-angle 20 --horn-length 0.024 --rod-length 0.125
```

| Value | What to measure |
|---|---|
| `--base-radius` | centre of the base to a servo shaft (where the horn turns) |
| `--platform-radius` | centre of the top plate to a rod's upper joint |
| `--base-pair-angle`, `--platform-pair-angle` | the angle between the two servo shafts (rod joints) of one pair, seen from the centre |
| `--horn-length` | servo shaft to the rod joint on the horn |
| `--rod-length` | between the centres of the rod's two joints |

The generator assumes the usual layout: three pairs of servos on a circle, each horn lying along
the circle and pointing towards its own rod's upper joint, level horns at the neutral pose. Servo 1
is the front one just left of the centre line; they count anticlockwise seen from above. Any other
layout is written by hand:

| Key in `[actuators]` | Meaning |
|---|---|
| `type = "rotary"` | servo arms (default: `"linear"`) |
| `horn_length`, `rod_length` | metres; one value, or one per servo |
| `horn_direction_deg` | where each level horn points, seen from above: 0 = forward (X), 90 = left (Y). The horn turns in the vertical plane through this direction |
| `reversed` | per servo: `true` if its horn rises when its pulse gets *shorter* (the mirror-image servo of each pair) |
| `servo_travel_deg` | what the servo turns between its shortest and its longest pulse (default 180); the firmware's `FIVEDX_SERVO_TRAVEL_DEG`. The horns are level at the middle |
| `min_angle_deg`, `max_angle_deg` | how far a horn may go below and above level (within −90 … 90) |
| `trim_deg` | per servo: added to the horn angle that is asked for, until every horn is level at neutral (a horn's splines put it a few degrees off) |
| `max_velocity_deg_s`, `max_acceleration_deg_s2` | what the servo does under load (a data sheet's "0.17 s / 60°" is 350°/s without load: take less) |
| `soft_margin_deg` | kept clear of `min_angle_deg` and `max_angle_deg` (default 2) |

`[geometry] base_joints` are then the points the horns turn about (on the servo shafts, in the
plane the rod joint moves in), `platform_joints` the rods' upper joints, and `neutral_position` the
top plate's centre when the horns are level. `calibration.actuator_offsets` is not used: a servo is
trimmed with `trim_deg`.

```bash
5dx controller check-platform my-platform.toml
```

prints how far the platform reaches on each axis with these horns, rods and angles, next to the
`[limits.position]` you set — keep the limits inside the reach.

## 3. The firmware

```bash
cd firmware/esp32-actuator-bridge
pio run -e esp32dev-serial-servo -t upload        # an ESP32 dev board on the USB cable
pio run -e esp32dev-wifi-servo -t upload          # the same over Wi-Fi: first write include/config_local.h, below
pio run -e uno-servo -t upload                    # an Arduino UNO on the USB cable; also nano-servo, nano-old-servo,
                                                  # mega-servo, leonardo-servo, micro-servo
```

| | |
|---|---|
| Signal wires | servo 1 … 6 on GPIO 18, 19, 21, 22, 23, 25 of an ESP32 (`FIVEDX_OUTPUT_PINS`); on pins 2, 3, 4, 5, 6, 7 of an Arduino (`FIVEDX_SERVO_PINS`) |
| Pulse | 50 Hz, 500 … 2500 µs over 180° (`FIVEDX_SERVO_MIN_US`, `FIVEDX_SERVO_MAX_US`, `FIVEDX_SERVO_TRAVEL_DEG`). A servo that takes 1000 … 2000 µs for 120°: `-D FIVEDX_SERVO_MIN_US=1000 -D FIVEDX_SERVO_MAX_US=2000 -D FIVEDX_SERVO_TRAVEL_DEG=120`, and `servo_travel_deg = 120` in the profile |
| Power | the servos on their own 5–6 V supply (six MG996R-class servos: 10 A), its minus joined to the board's GND. Never from the board's 5 V pin |
| Without commands | after 200 ms the servos go to the middle of their travel (horns level) at 60°/s, and stay there |
| Enable output, e-stop input | none unless you set `FIVEDX_ENABLE_PIN` / `FIVEDX_ESTOP_PIN` (an Arduino has the input only). A switch in the servos' supply is this model's emergency stop |

RC *linear* servos under a profile with linear actuators use the same pulse: `FIVEDX_RC_SERVO=1`,
`FIVEDX_ROTARY=0`, and your stroke in `FIVEDX_STROKE_UM` / `FIVEDX_PARK_UM`.

### An Arduino instead of the ESP32

An Arduino with an ATmega chip (UNO, Nano, Mega 2560, Leonardo, Micro) drives the six servos over
its USB cable and does nothing else: no network, no effects, no other actuators. Its values are
in `include/config_arduino.h`, with the names above (`FIVEDX_SERVO_MIN_US` …).

| | ESP32 | Arduino |
|---|---|---|
| `address` in the profile | `serial:///dev/ttyUSB0?board=esp32` | `serial:///dev/ttyACM0?board=arduino` (Windows: `serial://COM3?board=arduino`) |
| speed | 921600 baud | 250000 baud |
| when a program opens the port | nothing | an UNO, Nano or Mega restarts: the PC waits 2 s before its first command, and the servos get no pulse for a moment |
| pulse | from the chip's PWM unit, steps of 0.3 µs | from a timer interrupt (the Arduino *Servo* library), steps of 1 µs and a few µs of jitter |

`5dx controller ports` lists the USB ports with their addresses. `board=arduino` is what makes
the PC keep silent for those 2 s: a Mega's boot loader never starts the firmware while bytes keep
arriving. A Leonardo or Micro does not restart; `…?board=arduino&settle=0` saves the wait.

### A PCA9685 servo shield on the Arduino

With a PCA9685 board or shield ("16 x 12-bit PWM & Servo Shield", I2C on the SDA/SCL pins) the
servos plug into its channels instead of the Arduino's pins:

```bash
pio run -e uno-pca9685-servo -t upload
```

| | |
|---|---|
| servos | servo 1 … 6 on channels 0 … 5 (`FIVEDX_PCA9685_CHANNELS`), yellow or orange wire on the PWM row |
| supply | 5–6 V on the shield's V+/GND terminal, enough for six servos moving at once (micro servos: 3 A or more); never from the Arduino's 5 V pin. The shield's logic (VCC) comes from the Arduino |
| address | 0x40, every address pad open (`FIVEDX_PCA9685_ADDRESS`) |
| pulse | 50 Hz in steps of about 5 µs, from the shield's own clock: nominally 25 MHz, on many boards a few per cent off, and the pulses with it (`FIVEDX_PCA9685_OSC_HZ` if measured; otherwise `trim_deg`) |
| no answer from the shield | the board reports the fault OUTPUT and nothing moves: shield seated? its VCC on 5 V? the address pads? |

Everything else - the profile, `board=arduino`, the 2 s after the port is opened - is the same. When
the Arduino restarts, the shield keeps its last pulses until the firmware has started again.

### Over Wi-Fi

The ESP32 needs the network's name, its password and a fixed address in it. They go into a file of
your own that git leaves out, so that the password is never published with the repository:

```bash
cat > include/config_local.h <<'EOF'
#define FIVEDX_WIFI_SSID "your Wi-Fi"
#define FIVEDX_WIFI_PASSWORD "your password"
#define FIVEDX_IP 192, 168, 1, 101
#define FIVEDX_GATEWAY 192, 168, 1, 1
EOF
```

A `"` or `\` in the name or password is written `\"` or `\\`. The network must be a 2.4 GHz one, and the PC in it as well (by cable or Wi-Fi). The profile's
address is then `udp://192.168.1.101:47000`. Wi-Fi is for tests: its delays vary, and after
200 ms without a command the servos go to the middle.

## 4. First power-on

Fit the horns only after the first power-on: with the board running and nothing commanded, every
servo stands at the middle of its travel. Push each horn onto its servo as level as its splines
allow, then:

```bash
5dx controller nudge --platform my-platform.toml --actuator 1 --by 15     # servo 1: horn up 15 degrees, and back
```

| What you see | What to do |
|---|---|
| another servo moves | its signal wire is on the wrong pin: servo *n* belongs on the *n*-th pin |
| the horn goes down | flip that servo's entry in `reversed` |
| a horn is not level at rest | `trim_deg` for that servo: + raises it, − lowers it |

When every servo answers to its number and goes up, try whole poses (metres and radians; each one
is held and then left again):

```bash
5dx controller pose --platform my-platform.toml --pose 0,0,0.005,0,0,0 --hold 3     # 5 mm up
5dx controller pose --platform my-platform.toml --pose 0,0,0,0.07,0,0 --hold 3      # roll 4 degrees: right side down
5dx controller pose --platform my-platform.toml --pose 0,0,0,0,0.07,0 --hold 3      # pitch 4 degrees: front down
5dx controller pose --platform my-platform.toml --pose 0,0,0,0,0,0.1 --hold 3       # yaw 6 degrees: front to the left
```

A wrong direction now is a wrong `horn_direction_deg` or two legs exchanged.

## 5. How it is computed

For servo *i*: `b` the point its horn turns about, `p` its rod's upper joint for the pose (as for a
linear leg, [STEWART_KINEMATICS.md](STEWART_KINEMATICS.md) §2), `l = p − b`, horn length `a`, rod
length `s`, and `u = (cos β, sin β, 0)` the direction of the level horn. The horn's angle `α` above
level follows from the rod's length, `|l − a (cos α · u + sin α · z)| = s`:

```
M = 2 a l_z      N = 2 a (l · u)      L = |l|² + a² − s²
α = asin( L / √(M² + N²) ) − atan2(N, M)
servo travel = travel/2 ± (α + trim)          − for a reversed servo
```

`L / √(M² + N²)` reaches ±1 where horn and rod come into line: there the servo loses its grip on
the platform (a toggle point), and beyond it the pose cannot be reached at all. From 5° before
that point the travel asked for climbs steeply out of every servo's range, so such a pose is refused
by the same check that refuses a horn angle beyond `max_angle_deg`: the pose limiter and the
actuator guard of the show service scale the motion down before it gets there, and the Editor's
check marks it. The servo's speed and acceleration limits are applied to its travel, as a linear
actuator's are to its length.

## 6. What was checked

Unit tests (`tests/controller/test_rotary.py`, `tests/extractor/test_rotary_profile.py`): the rods
keep their length for every pose, forward and inverse kinematics agree, poses out of reach are
refused, the profile's mistakes are named, a programme plays on simulated servos inside their
range, the Editor fits a motion to the servos. `tests/controller/test_sessions.py`: `nudge`, `nudge`,
`pose` and the show service one after the other on a simulated servo board that stays on, over UDP
and over a (pseudo) serial port. `integration/run_theatre_integration.py` does the same with the real
commands and then plays two programmes through the Control Server. The firmware's servo
variants are compiled against stand-ins for the Arduino headers (`make -C
firmware/esp32-actuator-bridge/test/host check-main`).

The Arduino firmware runs on a PC as a program behind a pseudo-terminal, with the boards' habits
copied (a restart when the port is opened, a Mega's boot loader that a byte disturbs, nonsense at
the wrong speed): `tests/controller/test_arduino.py` and `integration/run_arduino_integration.py`
drive it with `nudge`, `pose` and a show through the Control Server. Its source also passes a
compiler's check for the three ATmega chips against the Arduino core's own headers
(`firmware/esp32-actuator-bridge/README.md`).

**Not run on hardware by the author**: no ESP32, no Arduino, no servo and no platform were available. The
pulse (50 Hz, 500–2500 µs) and the pins are what the firmware's settings say; check them on your
servos with `nudge` before the rods are on.
