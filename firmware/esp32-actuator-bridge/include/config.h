// 5Dx Editor - ESP32 firmware configuration (actuator bridge and/or effects node).
// Edit these values for each ESP32, then build and flash (see README.md in this folder).
// Values can also be overridden from platformio.ini with build_flags = -D NAME=value.
#pragma once

// Your own network values can live in include/config_local.h instead - the same #define lines for FIVEDX_WIFI_SSID,
// FIVEDX_WIFI_PASSWORD, FIVEDX_IP, FIVEDX_GATEWAY, FIVEDX_SUBNET. Git leaves that file out: a Wi-Fi password in
// there is never published with the repository.
#if defined(__has_include)
#if __has_include("config_local.h")
#include "config_local.h"
#endif
#endif

// ----------------------------------------------------------------- identity
#ifndef FIVEDX_PLATFORM_ID
#define FIVEDX_PLATFORM_ID 1  // must equal link_platform_id in the platform TOML (1..250); also this ESP32's effects-node id
#endif

// ------------------------------------------------------- what this ESP32 has
// The motion controller asks every ESP32 what it has and uses just that (docs/ESP32_EFFECTS_LINK.md):
//   FIVEDX_HAS_ACTUATORS 1   it moves a platform (motion link, UDP 47000).  0: an effects-only node
//   FIVEDX_HAS_DMX 1         a DMX512 line for effect devices (RS-485 transceiver on FIVEDX_DMX_TX_PIN)
//   FIVEDX_HAS_AUDIO 1       an I2S DAC (PCM5102A, UDA1334A, MAX98357A ...) feeding the amplifier of a
//                            bass shaker or subwoofer
// With neither DMX nor audio (and no seat buttons, FIVEDX_INPUT_COUNT below) the firmware is the plain
// actuator bridge and does not open the effects port.
#ifndef FIVEDX_HAS_ACTUATORS
#define FIVEDX_HAS_ACTUATORS 1
#endif
#ifndef FIVEDX_HAS_DMX
#define FIVEDX_HAS_DMX 0
#endif
#ifndef FIVEDX_HAS_AUDIO
#define FIVEDX_HAS_AUDIO 0
#endif

// ------------------------------------------------------------------ network
// Exactly one transport is the primary link; USB serial is always available as well.
//   FIVEDX_NET_ETHERNET 1 : wired LAN (LAN8720 PHY, e.g. WT32-ETH01, Olimex ESP32-POE)  [recommended]
//   FIVEDX_NET_WIFI     1 : Wi-Fi (only for bench tests; Wi-Fi latency jitter is not suitable for shows)
#ifndef FIVEDX_NET_ETHERNET
#define FIVEDX_NET_ETHERNET 1
#endif
#ifndef FIVEDX_NET_WIFI
#define FIVEDX_NET_WIFI 0
#endif
#define FIVEDX_UDP_PORT 47000

// Static addressing (dedicated theatre LAN, no DHCP dependency). One address per platform.
#ifndef FIVEDX_IP
#define FIVEDX_IP 192, 168, 10, 101
#endif
#ifndef FIVEDX_GATEWAY
#define FIVEDX_GATEWAY 192, 168, 10, 1
#endif
#ifndef FIVEDX_SUBNET
#define FIVEDX_SUBNET 255, 255, 255, 0
#endif

#ifndef FIVEDX_WIFI_SSID
#define FIVEDX_WIFI_SSID "theatre-motion"  // a 2.4 GHz network: the ESP32 has no 5 GHz radio
#endif
#ifndef FIVEDX_WIFI_PASSWORD
#define FIVEDX_WIFI_PASSWORD "change-me"
#endif

// LAN8720 wiring (WT32-ETH01 defaults)
#define FIVEDX_ETH_PHY_ADDR 1
#define FIVEDX_ETH_PHY_POWER 16
#define FIVEDX_ETH_PHY_MDC 23
#define FIVEDX_ETH_PHY_MDIO 18

#define FIVEDX_SERIAL_BAUD 921600  // USB serial link (COBS framed); also used for log output when idle

// --------------------------------------------------------------- actuators
// How many actuators this board drives: 6 for a Stewart platform, 3 or 2 for a motion seat - the
// number in the platform profile (the controller checks that both say the same). The first
// FIVEDX_AXES values of the lists below are used.
#ifndef FIVEDX_AXES
#define FIVEDX_AXES 6
#endif

// RC servos: FIVEDX_RC_SERVO 1 (the "-servo" environments of platformio.ini). The outputs carry the usual
// servo pulse - 50 Hz, FIVEDX_SERVO_MIN_US to FIVEDX_SERVO_MAX_US - for a small Stewart platform on six servo
// arms ([actuators] type = "rotary" in the profile). A servo's position is then counted in MICRO-RADIANS
// of its travel instead of micrometres (0 = the shortest pulse), and the servos park at the middle of
// their travel: horns level. There is no enable output and no e-stop input unless you give their pins.
// Power the servos from their own 5-6 V supply - never from the ESP32 - and join the grounds.
// RC "linear servos" under a profile with linear actuators: FIVEDX_RC_SERVO 1, FIVEDX_ROTARY 0, and your
// own FIVEDX_STROKE_UM and FIVEDX_PARK_UM (micrometres) here.
#ifndef FIVEDX_RC_SERVO
#define FIVEDX_RC_SERVO 0
#endif
#ifndef FIVEDX_ROTARY
#define FIVEDX_ROTARY FIVEDX_RC_SERVO  // 1: positions are angles (micro-radians); the controller checks it against the profile
#endif
#if FIVEDX_RC_SERVO
#ifndef FIVEDX_SERVO_TRAVEL_DEG
#define FIVEDX_SERVO_TRAVEL_DEG 180  // what the servo turns between the two pulses: servo_travel_deg of the profile
#endif
#ifndef FIVEDX_SERVO_MIN_US
#define FIVEDX_SERVO_MIN_US 500      // pulse (microseconds) at one end of the travel ...
#endif
#ifndef FIVEDX_SERVO_MAX_US
#define FIVEDX_SERVO_MAX_US 2500     // ... and at the other. Most 180-degree servos: 500-2500; some: 1000-2000 for 90-120 degrees
#endif
#define FIVEDX_PWM_FREQ_HZ 50
#define FIVEDX_PWM_BITS 16
#define FIVEDX_PWM_DUTY_MIN (static_cast<uint32_t>((FIVEDX_SERVO_MIN_US) * 65535.0 / 20000.0))
#define FIVEDX_PWM_DUTY_MAX (static_cast<uint32_t>((FIVEDX_SERVO_MAX_US) * 65535.0 / 20000.0))
#if FIVEDX_ROTARY
#define FIVEDX_SERVO_TRAVEL_URAD (static_cast<int32_t>((FIVEDX_SERVO_TRAVEL_DEG) * 17453.2925))
#define FIVEDX_STROKE_UM {FIVEDX_SERVO_TRAVEL_URAD, FIVEDX_SERVO_TRAVEL_URAD, FIVEDX_SERVO_TRAVEL_URAD, \
                        FIVEDX_SERVO_TRAVEL_URAD, FIVEDX_SERVO_TRAVEL_URAD, FIVEDX_SERVO_TRAVEL_URAD}
#define FIVEDX_PARK_UM {FIVEDX_SERVO_TRAVEL_URAD / 2, FIVEDX_SERVO_TRAVEL_URAD / 2, FIVEDX_SERVO_TRAVEL_URAD / 2, \
                      FIVEDX_SERVO_TRAVEL_URAD / 2, FIVEDX_SERVO_TRAVEL_URAD / 2, FIVEDX_SERVO_TRAVEL_URAD / 2}
#define FIVEDX_MAX_SPEED_UM_S 10500000   // 600 degrees/s: above what a profile allows its servos
#define FIVEDX_PARK_SPEED_UM_S 1050000   // 60 degrees/s to the middle
#endif
#if !defined(FIVEDX_OUTPUT_PINS) && !FIVEDX_NET_ETHERNET
#define FIVEDX_OUTPUT_PINS {18, 19, 21, 22, 23, 25}  // an ESP32 dev board: servo 1..6 signal wires (none is a boot pin)
#endif
#ifndef FIVEDX_ENABLE_PIN
#define FIVEDX_ENABLE_PIN -1
#endif
#ifndef FIVEDX_ESTOP_PIN
#define FIVEDX_ESTOP_PIN -1
#endif
#endif  // FIVEDX_RC_SERVO

// Stroke of each actuator in micrometres (0 = fully retracted). Must match the platform TOML.
#ifndef FIVEDX_STROKE_UM
#define FIVEDX_STROKE_UM {300000, 300000, 300000, 300000, 300000, 300000}
#endif
// Park position (micrometres) used after a communication timeout or on PARK.
#ifndef FIVEDX_PARK_UM
#define FIVEDX_PARK_UM {90000, 90000, 90000, 90000, 90000, 90000}
#endif
#ifndef FIVEDX_MAX_SPEED_UM_S
#define FIVEDX_MAX_SPEED_UM_S 480000   // slew limit while tracking (slightly above the controller limit)
#endif
#ifndef FIVEDX_PARK_SPEED_UM_S
#define FIVEDX_PARK_SPEED_UM_S 60000   // ramp speed to the park position
#endif
#define FIVEDX_TIMEOUT_MS 200          // communication watchdog
#define FIVEDX_STALE_MS 100            // commands older than this are discarded
#define FIVEDX_INVALID_BURST 20        // invalid packets per second that latch a fault

// ------------------------------------------------------------------ outputs
// What goes to each actuator's controller - exactly one of (docs/ACTUATORS.md):
//   FIVEDX_OUTPUT_PWM 1     a PWM position signal per actuator on FIVEDX_OUTPUT_PINS: servo drives with a PWM
//                           or (RC-filtered) analog input, or a PWM-to-0-10 V converter module   [the default]
//   FIVEDX_OUTPUT_DAC 1     an analog 0-10 V set-point per actuator from GP8403 I2C DACs (two channels each,
//                           e.g. DFRobot DFR0971, addresses FIVEDX_DAC_ADDR_FIRST, +1, +2 set on the modules): for
//                           servo drives, hydraulic valve amplifiers with a position card and servo-pneumatic
//                           positioners - their own loop holds the actuator. +-10 V or 4-20 mA: a signal converter.
//   FIVEDX_OUTPUT_VALVES 1  plain solenoid valves (control = "onoff" in the profile): an output per cylinder on
//                           FIVEDX_OUTPUT_PINS, on = extend, through a valve driver or relay module. Power the valves
//                           through FIVEDX_ENABLE_PIN (several ESP32 pins pulse briefly at boot).
#ifndef FIVEDX_OUTPUT_DAC
#define FIVEDX_OUTPUT_DAC 0
#endif
#ifndef FIVEDX_OUTPUT_VALVES
#define FIVEDX_OUTPUT_VALVES 0
#endif
#ifndef FIVEDX_OUTPUT_PWM
#define FIVEDX_OUTPUT_PWM (!FIVEDX_OUTPUT_DAC && !FIVEDX_OUTPUT_VALVES)
#endif
#ifndef FIVEDX_OUTPUT_PINS
#define FIVEDX_OUTPUT_PINS {2, 4, 12, 14, 15, 32}  // PWM or valves: one pin per actuator
#endif
#ifndef FIVEDX_PWM_FREQ_HZ
#define FIVEDX_PWM_FREQ_HZ 1000
#define FIVEDX_PWM_BITS 14
#define FIVEDX_PWM_DUTY_MIN 1638   // 10 % of 16383
#define FIVEDX_PWM_DUTY_MAX 14745  // 90 % of 16383
#endif
#define FIVEDX_VALVE_ACTIVE_HIGH 1  // 1: a valve output is high to extend; 0: low
#ifndef FIVEDX_DAC_ADDR_FIRST
#define FIVEDX_DAC_ADDR_FIRST 0x58  // GP8403 of actuators 1-2; actuators 3-4 at +1, 5-6 at +2
#endif
#define FIVEDX_DAC_CODE_RETRACTED 0      // 12-bit code (0 = 0 V, 4095 = 10 V) when fully retracted ...
#define FIVEDX_DAC_CODE_EXTENDED 4095    // ... and fully extended (swap them for a reversed input)

// Position sensors (optional): 4-20 mA or 0-10 V transducers in the actuators, read by ADS1115 I2C
// ADCs (four inputs each; actuators 1-4 at FIVEDX_ADC_ADDR_FIRST, 5-6 at +1). The positions go to the
// controller, which stops and parks a platform whose actuator does not follow its command; a sensor
// reading outside its valid range three times in a row is a FEEDBACK fault here.
// 4-20 mA through a 150 Ohm precision resistor to GND: 0.6-3.0 V; with FIVEDX_ADC_PGA 1 (+-4.096 V,
// 0.125 mV a step) that is 4800-24000; below 3.6 mA (4320) is a broken wire.
// 0-10 V: a divider to at most 3.3 V; set FIVEDX_SENSOR_RAW_MIN_VALID below 0 (no broken-wire check).
#ifndef FIVEDX_FEEDBACK
#define FIVEDX_FEEDBACK 0
#endif
#define FIVEDX_ADC_ADDR_FIRST 0x48
#define FIVEDX_ADC_PGA 1
#define FIVEDX_SENSOR_RAW_RETRACTED {4800, 4800, 4800, 4800, 4800, 4800}  // measure each one at commissioning
#define FIVEDX_SENSOR_RAW_EXTENDED {24000, 24000, 24000, 24000, 24000, 24000}
#define FIVEDX_SENSOR_RAW_MIN_VALID 4320
#define FIVEDX_SENSOR_RAW_MAX_VALID 24600

// The I2C bus of the DACs and ADCs (only with FIVEDX_OUTPUT_DAC or FIVEDX_FEEDBACK). On a WT32-ETH01
// with DAC outputs, 14 and 15 are free; with PWM outputs choose two other free pins (5 and 13).
#ifndef FIVEDX_I2C_SDA_PIN
#define FIVEDX_I2C_SDA_PIN 14
#endif
#ifndef FIVEDX_I2C_SCL_PIN
#define FIVEDX_I2C_SCL_PIN 15
#endif

// Supply / drive-ready input (optional): a pressure switch, "pump running", "drive ready". Lost for
// 50 ms while the platform runs or holds: a SUPPLY fault and the platform parks. GPIO36/39 suit it
// (input only, no internal pull-up: wire a defined level). -1: none.
#ifndef FIVEDX_READY_PIN
#define FIVEDX_READY_PIN -1
#endif
#define FIVEDX_READY_ACTIVE_HIGH 1  // 1: high = supply ok; 0: low = ok

// Optional "drive enable" output (high = enabled). Driven low on any fault, timeout or e-stop.
#ifndef FIVEDX_ENABLE_PIN
#define FIVEDX_ENABLE_PIN 33
#endif
// Optional safety-chain input (LOW = e-stop active). Informational only: the physical emergency
// stop must cut actuator and effect-device power independently of this firmware. While it is active
// the platform parks and the effects outputs are dark and silent. -1 disables the input.
// GPIO34-39 have no internal pull-up: wire the signal, or an external pull-up, before enabling it there.
#ifndef FIVEDX_ESTOP_PIN
#if FIVEDX_HAS_ACTUATORS
#define FIVEDX_ESTOP_PIN 35
#else
#define FIVEDX_ESTOP_PIN -1  // effects-only node: no input unless one is wired
#endif
#endif
#define FIVEDX_STATUS_LED_PIN -1  // -1: no LED

// ------------------------------------------------------------------ effects
#define FIVEDX_FX_UDP_PORT 47002  // the 5DFX link (DMX frames and bass sound from the motion controller)

// Seat buttons for interactive shows ("5dx play"): up to 8 push buttons, each between its pin
// and GND (the internal pull-up is used; a pressed button reads low). They are reported over the
// 5DFX link as the buttons "a", "b", "c", "d" ... of this platform's seat ([play] buttons in
// play.toml). Each button needs a pin that nothing else uses (the build stops if a pin is used twice
// or belongs to the platform outputs, DMX, I2S or Ethernet). On an ESP32 with Ethernet that also
// drives a platform, few pins are left: 5 and 13 have a pull-up; 36 and 39 are free too, but
// GPIO34-39 have NO internal pull-up - fit a 10 kOhm resistor from the pin to 3.3 V for a button
// there. An effects-only node has more free pins (2, 12, 14, 15 ...; avoid 12, a boot strapping pin).
#ifndef FIVEDX_INPUT_COUNT
#define FIVEDX_INPUT_COUNT 0  // 0: no buttons
#endif
#ifndef FIVEDX_INPUT_PINS
#define FIVEDX_INPUT_PINS {5, 36, 39, 13}  // as many pins as FIVEDX_INPUT_COUNT says (the first ones are used)
#endif
#define FIVEDX_INPUT_ACTIVE_LOW 1  // 1: button to GND with pull-up; 0: button to 3.3 V with an external pull-down

// DMX512 output: this pin is the UART transmit line to the DI input of an RS-485 transceiver (MAX485,
// SN75176, or better an isolated one); A/B of the transceiver are DMX data + / data -. If the
// transceiver's DE and /RE are not wired to 3.3 V, name the pin that drives them (it is held high).
// One second without DMX packets from the controller and the line is sent as all zero.
#ifndef FIVEDX_DMX_TX_PIN
#define FIVEDX_DMX_TX_PIN 17
#endif
#ifndef FIVEDX_DMX_DE_PIN
#define FIVEDX_DMX_DE_PIN -1
#endif
#define FIVEDX_DMX_REFRESH_HZ 40

// Audio output: I2S, 16 bit stereo at 32 kHz (left = channel 1, right = channel 2 of the venue patch's
// [output.esp32.audio]). The controller sends the bass at 4 kHz; it is interpolated eight-fold here.
// The DAC's line output goes to the amplifier of the shaker / subwoofer - never connect a shaker to
// the DAC or to the ESP32 directly.
#ifndef FIVEDX_I2S_BCK_PIN
#define FIVEDX_I2S_BCK_PIN 32
#endif
#ifndef FIVEDX_I2S_WS_PIN
#define FIVEDX_I2S_WS_PIN 33
#endif
#ifndef FIVEDX_I2S_DOUT_PIN
#define FIVEDX_I2S_DOUT_PIN 4
#endif
#define FIVEDX_AUDIO_CHANNELS 2
#define FIVEDX_AUDIO_RATE_HZ 4000
#define FIVEDX_AUDIO_UPSAMPLE 8
// Sound buffered before it plays; absorbs network jitter. 100 ms suits Ethernet, 200 ms Wi-Fi.
// The controller is told and sends the sound that much earlier.
#ifndef FIVEDX_AUDIO_BUFFER_MS
#define FIVEDX_AUDIO_BUFFER_MS 100
#endif
// The default pins above suit an effects-only node (FIVEDX_HAS_ACTUATORS 0). On an ESP32 that also
// drives a platform they collide with FIVEDX_OUTPUT_PINS / FIVEDX_ENABLE_PIN: choose free pins (the build
// stops with a message if a pin is used twice).
