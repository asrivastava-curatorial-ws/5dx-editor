// 5Dx Editor - Arduino firmware (src/main_arduino.cpp): the values of one board.
// Each can also be given in platformio.ini, after the environment's own flags:
//   build_flags = ${arduino.build_flags} -D FIVEDX_PLATFORM_ID=2 '-D FIVEDX_SERVO_PINS={8,9,10,11,12,13}'
#pragma once

#ifndef FIVEDX_PLATFORM_ID
#define FIVEDX_PLATFORM_ID 1  // must equal link_platform_id in the platform's profile (1..250)
#endif

#ifndef FIVEDX_AXES
#define FIVEDX_AXES 6  // servos on this board (1..6): the number of legs in the profile
#endif

// The servos on a PCA9685 board or shield (16 x 12-bit PWM, "16-channel servo shield"), reached over I2C on
// the SDA/SCL pins, in place of the Arduino's own pins: 1 (environment uno-pca9685-servo). The servos then
// plug into its channels, and their supply goes to its V+ terminal (5-6 V), never to the Arduino.
#ifndef FIVEDX_PCA9685
#define FIVEDX_PCA9685 0
#endif
#ifndef FIVEDX_PCA9685_ADDRESS
#define FIVEDX_PCA9685_ADDRESS 0x40  // all address pads open
#endif
#ifndef FIVEDX_PCA9685_CHANNELS
#define FIVEDX_PCA9685_CHANNELS {0, 1, 2, 3, 4, 5}  // the channel of servo 1..6 (0..15)
#endif
// The chip's own clock, nominally 25 MHz; on many boards it runs up to 10 % off, and every pulse with it.
// A servo that sits off the middle when parked although its horn is fitted level: measure, or set
// trim_deg in the profile.
#ifndef FIVEDX_PCA9685_OSC_HZ
#define FIVEDX_PCA9685_OSC_HZ 25000000UL
#endif

// Signal wires of servo 1..6 (not with FIVEDX_PCA9685): any digital pins, but not 0 and 1 on an UNO, Nano or Mega (those two
// are the USB link) and not the LED's pin.
#ifndef FIVEDX_SERVO_PINS
#define FIVEDX_SERVO_PINS {2, 3, 4, 5, 6, 7}
#endif

// The servos: what they turn between the two pulses (servo_travel_deg of the profile) and the pulse
// (microseconds) at each end. Most 180-degree servos: 500-2500; some: 1000-2000 for 90-120 degrees.
// The pulses must lie within 400-2600.
#ifndef FIVEDX_SERVO_TRAVEL_DEG
#define FIVEDX_SERVO_TRAVEL_DEG 180
#endif
#ifndef FIVEDX_SERVO_MIN_US
#define FIVEDX_SERVO_MIN_US 500
#endif
#ifndef FIVEDX_SERVO_MAX_US
#define FIVEDX_SERVO_MAX_US 2500
#endif

// 1: servo arms ([actuators] type = "rotary" in the profile) - the positions are angles, micro-radians
// of servo travel; the park position is the middle of the travel.
// 0: RC "linear servos" under a profile with linear actuators - then give FIVEDX_STROKE_UM and
// FIVEDX_PARK_UM (micrometres, six values each) as well.
#ifndef FIVEDX_ROTARY
#define FIVEDX_ROTARY 1
#endif
#if FIVEDX_ROTARY
#define FIVEDX_SERVO_TRAVEL_URAD (static_cast<int32_t>((FIVEDX_SERVO_TRAVEL_DEG) * 17453.2925))
#define FIVEDX_STROKE_UM {FIVEDX_SERVO_TRAVEL_URAD, FIVEDX_SERVO_TRAVEL_URAD, FIVEDX_SERVO_TRAVEL_URAD, \
                        FIVEDX_SERVO_TRAVEL_URAD, FIVEDX_SERVO_TRAVEL_URAD, FIVEDX_SERVO_TRAVEL_URAD}
#define FIVEDX_PARK_UM {FIVEDX_SERVO_TRAVEL_URAD / 2, FIVEDX_SERVO_TRAVEL_URAD / 2, FIVEDX_SERVO_TRAVEL_URAD / 2, \
                      FIVEDX_SERVO_TRAVEL_URAD / 2, FIVEDX_SERVO_TRAVEL_URAD / 2, FIVEDX_SERVO_TRAVEL_URAD / 2}
#define FIVEDX_MAX_SPEED_UM_S 10500000  // 600 degrees/s: above what a profile allows its servos
#define FIVEDX_PARK_SPEED_UM_S 1050000  // 60 degrees/s to the middle
#else
#if !defined(FIVEDX_STROKE_UM) || !defined(FIVEDX_PARK_UM)
#error "FIVEDX_ROTARY=0 (linear RC servos): give FIVEDX_STROKE_UM and FIVEDX_PARK_UM too, six values each, e.g. '-D FIVEDX_STROKE_UM={100000,100000,100000,100000,100000,100000}'"
#endif
#ifndef FIVEDX_MAX_SPEED_UM_S
#define FIVEDX_MAX_SPEED_UM_S 480000  // slew limit while tracking (slightly above the controller's limit)
#endif
#ifndef FIVEDX_PARK_SPEED_UM_S
#define FIVEDX_PARK_SPEED_UM_S 60000  // ramp speed to the park position
#endif
#endif

// The USB link. 250000 baud is exact on a 16 MHz ATmega (115200 is 2 % off) and carries 200 commands a
// second with their answers; a Leonardo or Micro (USB in the chip itself) works at any value. The
// Motion Controller's address says the same: serial:///dev/ttyACM0?board=arduino
#ifndef FIVEDX_SERIAL_BAUD
#define FIVEDX_SERIAL_BAUD 250000
#endif

#define FIVEDX_TIMEOUT_MS 200    // communication watchdog: no valid command for this long - fault, and park
// Commands "older than" a time are not looked for (0): the ceramic resonator of an UNO or Mega is up
// to 0.5 % off, which would look like commands getting older, and a USB cable does not hold them back.
#define FIVEDX_STALE_MS 0
#define FIVEDX_INVALID_BURST 20  // invalid packets per second that latch a fault

// Optional safety-chain input (LOW = e-stop active; the internal pull-up is on, so an unused or broken
// wire reads "not active"). Informational only: the physical emergency stop must cut the servos' supply
// independently of this firmware. While it is active the servos hold where they are. -1: no input.
#ifndef FIVEDX_ESTOP_PIN
#define FIVEDX_ESTOP_PIN -1
#endif

// The LED: on while tracking, fast blink on a fault, slow blink parked, a short flash when idle. -1: none.
#ifndef FIVEDX_STATUS_LED_PIN
#define FIVEDX_STATUS_LED_PIN LED_BUILTIN
#endif

#define FIVEDX_UPDATE_US 4000        // the outputs are worked out every 4 ms (a servo takes a pulse every 20 ms)
#define FIVEDX_STATUS_PERIOD_MS 100  // a STATUS at least this often once a controller has been heard
