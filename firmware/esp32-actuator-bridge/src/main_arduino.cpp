// 5Dx Editor - Arduino firmware (Arduino framework, PlatformIO): an Arduino with an ATmega chip
// (UNO, Nano, Mega 2560, Leonardo, Micro) in place of the ESP32, for a small Stewart platform on six RC
// servos over the USB cable.
//
// It speaks the link of the ESP32 firmware's servo build (src/main.cpp with FIVEDX_RC_SERVO): COMMAND
// packets from the motion controller, COBS framed, checked by the portable LinkGuard (fivedx_link);
// one servo pulse per actuator (the Arduino Servo library, or a PCA9685 servo shield over I2C with
// FIVEDX_PCA9685); every accepted command is answered with a
// STATUS packet. Nothing else: no network, no effects, no position sensors, no other kind of actuator -
// those need the ESP32.
//
// What differs from the ESP32, for whoever uses it:
//   * 250000 baud (config_arduino.h); the Motion Controller's address is  serial://PORT?board=arduino
//   * an UNO, Nano or Mega restarts whenever a program opens its USB port, and its boot loader must be
//     left alone for a moment: the Motion Controller waits 2 s before its first command (board=arduino)
//   * the pulses are made by a timer interrupt: they are a few microseconds less steady than the ESP32's
//
// SAFETY: this firmware is NOT a safety system. It brings the servos to the middle of their travel when
// the controller stops talking - a convenience, not a safety function. A switch that removes the servos'
// supply is mandatory. A platform on RC servos carries a model, never a person.
#if !defined(ARDUINO_ARCH_ESP32)  // the ESP32 is src/main.cpp

#include <Arduino.h>

#include "config_arduino.h"
#if FIVEDX_PCA9685
#include <Wire.h>
#else
#include <Servo.h>
#endif
#include "fivedx_link.h"

namespace {

// The window the Servo library is given: wider than any servo's, so that the pulses of config_arduino.h
// pass unchanged (the library stores its limits in steps of 4 us around 544 and 2400).
const int kPulseFloorUs = 400;
const int kPulseCeilUs = 2600;

static_assert(FIVEDX_AXES >= 1 && FIVEDX_AXES <= fivedx::kAxes, "FIVEDX_AXES: 1 to 6 servos");
static_assert(FIVEDX_SERVO_MIN_US >= kPulseFloorUs && FIVEDX_SERVO_MAX_US <= kPulseCeilUs && FIVEDX_SERVO_MIN_US < FIVEDX_SERVO_MAX_US,
              "FIVEDX_SERVO_MIN_US / FIVEDX_SERVO_MAX_US: 400 to 2600 microseconds, the smaller one first");

#if FIVEDX_PCA9685
// The servos are on the shield: no pin of the Arduino makes a pulse.
constexpr int kServoPins[fivedx::kAxes] = {-1, -1, -1, -1, -1, -1};
constexpr int kChannels[fivedx::kAxes] = FIVEDX_PCA9685_CHANNELS;
constexpr bool channelApartFrom(int ch, int last) { return last < 0 || (kChannels[last] != ch && channelApartFrom(ch, last - 1)); }
constexpr bool channelsValid(int last) {
  return last < 0 || (kChannels[last] >= 0 && kChannels[last] <= 15 && channelApartFrom(kChannels[last], last - 1) && channelsValid(last - 1));
}
static_assert(channelsValid(FIVEDX_AXES - 1), "FIVEDX_PCA9685_CHANNELS: channels 0 to 15, each once");
static_assert(FIVEDX_PCA9685_ADDRESS >= 0x40 && FIVEDX_PCA9685_ADDRESS <= 0x7F, "FIVEDX_PCA9685_ADDRESS: 0x40 to 0x7F");
static_assert(FIVEDX_PCA9685_OSC_HZ >= 20000000UL && FIVEDX_PCA9685_OSC_HZ <= 30000000UL, "FIVEDX_PCA9685_OSC_HZ: 20 to 30 MHz");
// 50 pulses a second: the prescaler that comes nearest (121 at 25 MHz), and a pulse in its 4096 steps.
constexpr uint32_t kPcaDivider = (FIVEDX_PCA9685_OSC_HZ + 4096UL * 25UL) / (4096UL * 50UL);  // prescale + 1
static_assert(kPcaDivider >= 4 && kPcaDivider <= 256, "PCA9685: no prescaler for 50 Hz");
uint16_t pcaSteps(int us) {
  return static_cast<uint16_t>((static_cast<uint32_t>(us) * (FIVEDX_PCA9685_OSC_HZ / 1000UL) + kPcaDivider * 500UL) / (kPcaDivider * 1000UL));
}
#else
constexpr int kServoPins[fivedx::kAxes] = FIVEDX_SERVO_PINS;
#endif

// Every pin once, and none of them the USB link's.
constexpr bool pinApartFrom(int pin, int last) { return last < 0 || (kServoPins[last] != pin && pinApartFrom(pin, last - 1)); }
constexpr bool pinIsFree(int pin) { return pin < 0 || pinApartFrom(pin, FIVEDX_AXES - 1); }
#if !FIVEDX_PCA9685
constexpr bool servoPinsDiffer(int last) { return last <= 0 || (pinApartFrom(kServoPins[last], last - 1) && servoPinsDiffer(last - 1)); }
static_assert(servoPinsDiffer(FIVEDX_AXES - 1), "FIVEDX_SERVO_PINS: a pin is given twice");
#endif
static_assert(pinIsFree(FIVEDX_ESTOP_PIN) && pinIsFree(FIVEDX_STATUS_LED_PIN),
              "the e-stop input or the LED is on a servo's pin: choose other pins (config_arduino.h)");
static_assert(FIVEDX_ESTOP_PIN < 0 || FIVEDX_ESTOP_PIN != FIVEDX_STATUS_LED_PIN, "the e-stop input is on the LED's pin");
#if !defined(USBCON)  // a board whose USB link is the chip's serial port (UNO, Nano, Mega): pins 0 and 1
static_assert(pinIsFree(0) && pinIsFree(1) && (FIVEDX_ESTOP_PIN < 0 || FIVEDX_ESTOP_PIN > 1) &&
                  (FIVEDX_STATUS_LED_PIN < 0 || FIVEDX_STATUS_LED_PIN > 1),
              "pins 0 and 1 are the USB link of this board: choose other pins (config_arduino.h)");
#endif

fivedx::GuardConfig makeConfig() {
  fivedx::GuardConfig c;
  const int32_t stroke[fivedx::kAxes] = FIVEDX_STROKE_UM;
  const int32_t park[fivedx::kAxes] = FIVEDX_PARK_UM;
  c.platform_id = FIVEDX_PLATFORM_ID;
  for (uint8_t i = 0; i < fivedx::kAxes; ++i) {
    c.stroke_um[i] = stroke[i];
    c.park_um[i] = park[i];
  }
  c.max_speed_um_s = FIVEDX_MAX_SPEED_UM_S;
  c.park_speed_um_s = FIVEDX_PARK_SPEED_UM_S;
  c.timeout_ms = FIVEDX_TIMEOUT_MS;
  c.stale_ms = FIVEDX_STALE_MS;
  c.invalid_burst = FIVEDX_INVALID_BURST;
  c.axes = FIVEDX_AXES;
  c.valves = false;
  c.capabilities = FIVEDX_ROTARY ? fivedx::kCapRotary : 0;
  return c;
}

fivedx::LinkGuard guard(makeConfig());
#if FIVEDX_PCA9685
// One register write; false when the shield did not answer (missing, no power to its chip, wrong address).
bool pcaWrite(uint8_t reg, const uint8_t* data, uint8_t n) {
  Wire.beginTransmission(static_cast<uint8_t>(FIVEDX_PCA9685_ADDRESS));
  Wire.write(reg);
  for (uint8_t i = 0; i < n; ++i) Wire.write(data[i]);
  return Wire.endTransmission() == 0;
}
bool pcaMode1(uint8_t value) { return pcaWrite(0x00, &value, 1); }
bool pcaPulse(uint8_t servo, int us) {  // LEDn_ON = 0, LEDn_OFF = the pulse's end
  const uint16_t off = pcaSteps(us);
  const uint8_t regs[4] = {0, 0, static_cast<uint8_t>(off & 0xFF), static_cast<uint8_t>(off >> 8)};
  return pcaWrite(static_cast<uint8_t>(0x06 + 4 * kChannels[servo]), regs, 4);
}
void setPulse(uint8_t servo, int us) {
  if (!pcaPulse(servo, us)) guard.inputFault(fivedx::kFaultOutput);  // the controller sees a fault, not a still platform
}
#else
Servo servos[FIVEDX_AXES];
void setPulse(uint8_t servo, int us) { servos[servo].writeMicroseconds(us); }
#endif
int last_us[FIVEDX_AXES];
bool heard = false;  // a controller has been heard: it gets a STATUS at least every FIVEDX_STATUS_PERIOD_MS
uint32_t last_status_ms = 0;
uint32_t last_update_us = 0;
uint8_t serial_buf[64];  // a COMMAND is 53 bytes on the line
uint8_t serial_len = 0;

// The pulse for a position: FIVEDX_SERVO_MIN_US at 0, FIVEDX_SERVO_MAX_US at the end of the travel.
int pulseUs(float position, int32_t travel) {
  float f = travel > 0 ? position / static_cast<float>(travel) : 0.0f;
  if (!(f > 0.0f)) f = 0.0f;
  if (f > 1.0f) f = 1.0f;
  return static_cast<int>(static_cast<float>(FIVEDX_SERVO_MIN_US) + f * static_cast<float>(FIVEDX_SERVO_MAX_US - FIVEDX_SERVO_MIN_US) + 0.5f);
}

void writeOutputs() {
  const float* out = guard.output();
  for (uint8_t i = 0; i < FIVEDX_AXES; ++i) {
    const int us = pulseUs(out[i], guard.config().stroke_um[i]);
    if (us != last_us[i]) {
      setPulse(i, us);
      last_us[i] = us;
    }
  }
}

void sendStatus(uint32_t now_ms) {
  fivedx::Status st;
  guard.makeStatus(now_ms, st);
  uint8_t pkt[fivedx::kStatusSize];
  fivedx::encodeStatus(st, pkt);
  uint8_t framed[fivedx::kStatusSize + fivedx::kStatusSize / 254 + 2];
  size_t n = fivedx::cobsEncode(pkt, sizeof(pkt), framed);
  framed[n++] = 0;
  Serial.write(framed, n);
  last_status_ms = now_ms;
}

void pollSerial(uint32_t now_ms) {
  while (Serial.available() > 0) {
    const int c = Serial.read();
    if (c < 0) break;
    if (c == 0) {  // frame delimiter
      uint8_t decoded[sizeof(serial_buf)];
      size_t len = 0;
      const bool ok = fivedx::cobsDecode(serial_buf, serial_len, decoded, len);
      serial_len = 0;
      if (ok && guard.handle(decoded, len, now_ms)) {
        heard = true;
        sendStatus(now_ms);
      } else if (!ok) {
        guard.handle(decoded, 0, now_ms);  // counted as invalid
      }
    } else if (serial_len < sizeof(serial_buf)) {
      serial_buf[serial_len++] = static_cast<uint8_t>(c);
    } else {
      serial_len = 0;  // oversize frame: drop
    }
  }
}

void updateLed(uint32_t now_ms) {
  if (FIVEDX_STATUS_LED_PIN < 0) return;
  bool on;
  switch (guard.state()) {
    case fivedx::DeviceState::Running: on = true; break;                       // solid: tracking
    case fivedx::DeviceState::Fault: on = (now_ms / 100) % 2 != 0; break;      // fast blink: fault
    case fivedx::DeviceState::Parking:
    case fivedx::DeviceState::Parked: on = (now_ms / 500) % 2 != 0; break;     // slow blink: parked
    default: on = (now_ms / 100) % 20 == 0; break;                             // short flash: idle
  }
  digitalWrite(static_cast<uint8_t>(FIVEDX_STATUS_LED_PIN), on ? HIGH : LOW);
}

}  // namespace

void setup() {
  Serial.begin(FIVEDX_SERIAL_BAUD);
  if (FIVEDX_ESTOP_PIN >= 0) pinMode(static_cast<uint8_t>(FIVEDX_ESTOP_PIN), INPUT_PULLUP);
  if (FIVEDX_STATUS_LED_PIN >= 0) pinMode(static_cast<uint8_t>(FIVEDX_STATUS_LED_PIN), OUTPUT);
  const float* out = guard.output();  // the park position
#if FIVEDX_PCA9685
  Wire.begin();
  Wire.setClock(400000UL);
#if defined(WIRE_HAS_TIMEOUT)
  Wire.setWireTimeout(3000, true);  // a shield that hangs the bus must not hang the link
#endif
  // Asleep, the prescaler for 50 Hz, the six pulses; then awake, and the outputs start
  // with the park positions (until then they are off: the chip starts with every output off).
  const uint8_t divider = static_cast<uint8_t>(kPcaDivider - 1);
  bool ok = pcaMode1(0x30) && pcaWrite(0xFE, &divider, 1);  // asleep, auto-increment: a pulse is 4 registers
  for (uint8_t i = 0; i < FIVEDX_AXES; ++i) {
    const int us = pulseUs(out[i], guard.config().stroke_um[i]);
    ok = pcaPulse(i, us) && ok;
    last_us[i] = us;
  }
  ok = pcaMode1(0x20) && ok;
  delayMicroseconds(600);  // the oscillator starts within 500 us
  ok = pcaMode1(0xA0) && ok;
  if (!ok) guard.inputFault(fivedx::kFaultOutput);
#else
  for (uint8_t i = 0; i < FIVEDX_AXES; ++i) {
    const int us = pulseUs(out[i], guard.config().stroke_um[i]);
    servos[i].writeMicroseconds(us);  // before the first pulse is made ...
    servos[i].attach(kServoPins[i], kPulseFloorUs, kPulseCeilUs);
    servos[i].writeMicroseconds(us);  // ... and again within the limits just given
    last_us[i] = us;
  }
#endif
  last_update_us = micros();
}

void loop() {
  const uint32_t now_ms = millis();
  pollSerial(now_ms);
  const uint32_t now_us = micros();
  const uint32_t elapsed = now_us - last_update_us;
  if (elapsed >= FIVEDX_UPDATE_US) {
    if (FIVEDX_ESTOP_PIN >= 0) guard.setEstop(digitalRead(static_cast<uint8_t>(FIVEDX_ESTOP_PIN)) == LOW);
    guard.update(now_ms, static_cast<float>(elapsed) * 1e-6f);
    last_update_us = now_us;
    writeOutputs();
    updateLed(now_ms);
  }
  if (heard && static_cast<uint32_t>(now_ms - last_status_ms) >= FIVEDX_STATUS_PERIOD_MS) sendStatus(now_ms);  // keep-alive
}

#endif  // !ARDUINO_ARCH_ESP32
