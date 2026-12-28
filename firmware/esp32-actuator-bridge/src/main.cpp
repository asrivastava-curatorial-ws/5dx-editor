// 5Dx Editor - ESP32 firmware (Arduino framework, PlatformIO): actuator bridge and effects node.
//
// Actuator bridge (FIVEDX_HAS_ACTUATORS): receives COMMAND packets from the motion controller (UDP over
// Ethernet/Wi-Fi, or COBS-framed USB serial), validates them with the portable LinkGuard
// (fivedx_link), drives one position command output per actuator and answers every command with a
// STATUS packet.
//
// Effects node (FIVEDX_HAS_DMX and/or FIVEDX_HAS_AUDIO): receives DMX slot values and a low-rate stream of
// bass sound from the motion controller on a second UDP port, with the portable Node (fivedx_fx),
// and puts them out on a DMX512 line (UART + RS-485 transceiver) and an I2S DAC. It tells the
// controller what it has; without DMX and audio the effects port is not even opened. The effects run
// in tasks of their own on the other processor core and never wait for, or hold up, the motion loop.
//
// SAFETY: this firmware is NOT a safety system. It parks the actuators on communication loss and
// sends dark DMX frames and silence when the controller stops talking or the emergency-stop input is
// active - conveniences, not safety functions. An independent, hard-wired emergency stop that removes
// the power of the actuators and of every effect device that must stop is mandatory.
#include <Arduino.h>

#include "config.h"

#if FIVEDX_NET_ETHERNET
#include <ETH.h>
#endif
#if FIVEDX_NET_WIFI
#include <WiFi.h>
#endif
#include <WiFiUdp.h>

#define FIVEDX_HAS_INPUTS (FIVEDX_INPUT_COUNT > 0)
#define FIVEDX_FX (FIVEDX_HAS_DMX || FIVEDX_HAS_AUDIO || FIVEDX_HAS_INPUTS)

#if FIVEDX_HAS_ACTUATORS
#include "fivedx_io.h"
#include "fivedx_link.h"
#if FIVEDX_OUTPUT_DAC || FIVEDX_FEEDBACK
#include <Wire.h>
#endif
#endif
#if FIVEDX_FX
#include <string.h>

#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <freertos/task.h>

#include "fivedx_fx.h"
#if FIVEDX_HAS_DMX
#include <driver/uart.h>
#endif
#if FIVEDX_HAS_AUDIO
#include <driver/i2s.h>
#endif
#endif

namespace {

bool network_up = false;

// ================================================================================ actuator bridge
#if FIVEDX_HAS_ACTUATORS

static_assert(FIVEDX_AXES >= 1 && FIVEDX_AXES <= fivedx::kAxes, "FIVEDX_AXES: 1 to 6 actuators");
static_assert(FIVEDX_OUTPUT_PWM + FIVEDX_OUTPUT_DAC + FIVEDX_OUTPUT_VALVES == 1,
              "choose exactly one of FIVEDX_OUTPUT_PWM, FIVEDX_OUTPUT_DAC, FIVEDX_OUTPUT_VALVES");
#define FIVEDX_I2C (FIVEDX_OUTPUT_DAC || FIVEDX_FEEDBACK)

// Every pin of the platform side, once: outputs, I2C, enable, e-stop, LED, ready, and not Ethernet's.
constexpr int kOutputPins[fivedx::kAxes] = FIVEDX_OUTPUT_PINS;
constexpr bool ethernetPin(int pin) {
  return FIVEDX_NET_ETHERNET && (pin == 0 || pin == FIVEDX_ETH_PHY_POWER || pin == FIVEDX_ETH_PHY_MDC || pin == FIVEDX_ETH_PHY_MDIO ||
                               pin == 19 || pin == 21 || pin == 22 || pin == 25 || pin == 26 || pin == 27);
}
// (The ESP32's Arduino core 2.x compiles as C++11: there a constexpr function is a single return statement.)
constexpr bool isOutputPin(int pin, int last) { return last >= 0 && (kOutputPins[last] == pin || isOutputPin(pin, last - 1)); }
constexpr bool motionPinUsed(int pin) {
  return pin >= 0 && (((FIVEDX_OUTPUT_PWM || FIVEDX_OUTPUT_VALVES) && isOutputPin(pin, FIVEDX_AXES - 1)) ||
                      (FIVEDX_I2C && (pin == FIVEDX_I2C_SDA_PIN || pin == FIVEDX_I2C_SCL_PIN)) || pin == FIVEDX_ENABLE_PIN ||
                      pin == FIVEDX_ESTOP_PIN || pin == FIVEDX_STATUS_LED_PIN || pin == FIVEDX_READY_PIN);
}
constexpr int kNoPin = -1000;  // a function this build does not have
constexpr int givenPin(int pin) { return pin >= 0 ? pin : kNoPin; }
constexpr int motionPin(int k) {  // 0-5: the outputs, 6-7: I2C, 8-11: enable, e-stop, LED, ready
  return k < fivedx::kAxes ? ((FIVEDX_OUTPUT_PWM || FIVEDX_OUTPUT_VALVES) && k < FIVEDX_AXES ? kOutputPins[k] : kNoPin)
         : k == 6          ? (FIVEDX_I2C ? FIVEDX_I2C_SDA_PIN : kNoPin)
         : k == 7          ? (FIVEDX_I2C ? FIVEDX_I2C_SCL_PIN : kNoPin)
                           : givenPin(k == 8 ? FIVEDX_ENABLE_PIN : k == 9 ? FIVEDX_ESTOP_PIN : k == 10 ? FIVEDX_STATUS_LED_PIN : FIVEDX_READY_PIN);
}
constexpr bool apartFromEarlier(int pin, int k) { return k < 0 || (motionPin(k) != pin && apartFromEarlier(pin, k - 1)); }
constexpr bool motionPinsOk(int k = 11) {
  return k < 0 || ((motionPin(k) == kNoPin || (!ethernetPin(motionPin(k)) && apartFromEarlier(motionPin(k), k - 1))) && motionPinsOk(k - 1));
}
static_assert(motionPinsOk(), "a platform pin (outputs, I2C, enable, e-stop, LED, ready) is used twice or is an Ethernet pin: "
                              "choose free pins in config.h (FIVEDX_OUTPUT_PINS, FIVEDX_I2C_SDA_PIN / _SCL_PIN, FIVEDX_READY_PIN)");

constexpr uint16_t capabilities() {
  return static_cast<uint16_t>((FIVEDX_FEEDBACK ? fivedx::kCapMeasured : 0) | (FIVEDX_OUTPUT_DAC ? fivedx::kCapOutputDac : 0) |
                               (FIVEDX_OUTPUT_VALVES ? fivedx::kCapOutputValves : 0) | (FIVEDX_READY_PIN >= 0 ? fivedx::kCapSupplyInput : 0) |
                               (FIVEDX_ROTARY ? fivedx::kCapRotary : 0));
}

fivedx::GuardConfig makeConfig() {
  fivedx::GuardConfig c;
  const int32_t stroke[fivedx::kAxes] = FIVEDX_STROKE_UM;
  const int32_t park[fivedx::kAxes] = FIVEDX_PARK_UM;
  c.platform_id = FIVEDX_PLATFORM_ID;
  for (int i = 0; i < fivedx::kAxes; ++i) {
    c.stroke_um[i] = stroke[i];
    c.park_um[i] = park[i];
  }
  c.max_speed_um_s = FIVEDX_MAX_SPEED_UM_S;
  c.park_speed_um_s = FIVEDX_PARK_SPEED_UM_S;
  c.timeout_ms = FIVEDX_TIMEOUT_MS;
  c.stale_ms = FIVEDX_STALE_MS;
  c.invalid_burst = FIVEDX_INVALID_BURST;
  c.axes = FIVEDX_AXES;
  c.valves = FIVEDX_OUTPUT_VALVES;
  c.capabilities = capabilities();
  return c;
}

fivedx::LinkGuard guard(makeConfig());
WiFiUDP udp;
IPAddress peer_ip;
uint16_t peer_port = 0;
bool peer_is_serial = false;
uint32_t last_status_ms = 0;
uint32_t last_update_us = 0;
uint8_t serial_buf[128];
size_t serial_len = 0;
const int32_t kStroke[fivedx::kAxes] = FIVEDX_STROKE_UM;

#if FIVEDX_OUTPUT_DAC
uint16_t dac_sent[fivedx::kAxes];       // the code each channel has (0xFFFF: not yet written)
int dac_next = 0;                       // round robin: a few channels per millisecond, the I2C bus stays short
uint32_t dac_refresh_ms = 0;
bool dac_error = false;

bool i2cWrite(uint8_t address, const uint8_t* bytes, size_t n) {
  Wire.beginTransmission(address);
  Wire.write(bytes, n);
  return Wire.endTransmission() == 0;
}
#endif

#if FIVEDX_FEEDBACK
const int16_t kRawRetracted[fivedx::kAxes] = FIVEDX_SENSOR_RAW_RETRACTED;
const int16_t kRawExtended[fivedx::kAxes] = FIVEDX_SENSOR_RAW_EXTENDED;
fivedx::io::FeedbackScanner scanner(FIVEDX_AXES);
fivedx::io::SensorWatch sensors[fivedx::kAxes];

void pollFeedback(uint32_t now_us) {
  const int axis = scanner.axis();
  const uint8_t address = fivedx::io::adcAddress(axis, FIVEDX_ADC_ADDR_FIRST);
  switch (scanner.next(now_us)) {
    case fivedx::io::FeedbackScanner::Action::Start: {
      const uint16_t cfg = fivedx::io::ads1115Config(fivedx::io::adcInput(axis), FIVEDX_ADC_PGA);
      Wire.beginTransmission(address);
      Wire.write(fivedx::io::kAdsConfig);
      Wire.write(static_cast<uint8_t>(cfg >> 8));
      Wire.write(static_cast<uint8_t>(cfg & 0xFF));
      if (Wire.endTransmission() != 0) {
        sensors[axis].bad();
        scanner.result(false, 0);
      }
      break;
    }
    case fivedx::io::FeedbackScanner::Action::Read: {
      Wire.beginTransmission(address);
      Wire.write(fivedx::io::kAdsConversion);
      bool ok = Wire.endTransmission() == 0 && Wire.requestFrom(address, static_cast<uint8_t>(2)) == 2;
      int16_t raw = 0;
      if (ok) {
        const int hi = Wire.read();
        const int lo = Wire.read();
        raw = static_cast<int16_t>((hi << 8) | (lo & 0xFF));  // big endian, two's complement
      }
      const fivedx::io::SensorScale scale = {kRawRetracted[axis], kRawExtended[axis], FIVEDX_SENSOR_RAW_MIN_VALID,
                                           FIVEDX_SENSOR_RAW_MAX_VALID};
      float um = 0.0f;
      if (ok && fivedx::io::sensorUm(raw, scale, kStroke[axis], um)) {
        sensors[axis].good(um);
      } else {
        sensors[axis].bad();
      }
      scanner.result(ok, raw);
      break;
    }
    default:
      break;
  }
  for (int i = 0; i < FIVEDX_AXES; ++i) {
    if (sensors[i].failed()) guard.inputFault(fivedx::kFaultFeedback);
  }
}
#endif

#if FIVEDX_READY_PIN >= 0
fivedx::io::ReadyInput ready_input;

void pollReady(uint32_t now_ms) {
  const bool high = digitalRead(FIVEDX_READY_PIN) == HIGH;
  const bool ok = ready_input.update(high == static_cast<bool>(FIVEDX_READY_ACTIVE_HIGH), now_ms);
  const fivedx::DeviceState s = guard.state();
  if (!ok && (s == fivedx::DeviceState::Running || s == fivedx::DeviceState::Hold)) guard.inputFault(fivedx::kFaultSupply);
}
#endif

void setupOutputs() {
#if FIVEDX_OUTPUT_PWM
  for (int i = 0; i < FIVEDX_AXES; ++i) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcAttach(kOutputPins[i], FIVEDX_PWM_FREQ_HZ, FIVEDX_PWM_BITS);
#else
    ledcSetup(i, FIVEDX_PWM_FREQ_HZ, FIVEDX_PWM_BITS);
    ledcAttachPin(kOutputPins[i], i);
#endif
  }
#endif
#if FIVEDX_OUTPUT_VALVES
  for (int i = 0; i < FIVEDX_AXES; ++i) {
    pinMode(kOutputPins[i], OUTPUT);
    digitalWrite(kOutputPins[i], FIVEDX_VALVE_ACTIVE_HIGH ? LOW : HIGH);  // off: the valve's rest position
  }
#endif
#if FIVEDX_I2C
  Wire.begin(FIVEDX_I2C_SDA_PIN, FIVEDX_I2C_SCL_PIN, 400000);
  Wire.setTimeOut(3);  // ms: a missing module must not stall the motion loop
#endif
#if FIVEDX_OUTPUT_DAC
  for (int i = 0; i < fivedx::kAxes; ++i) dac_sent[i] = 0xFFFF;
  for (int m = 0; m < (FIVEDX_AXES + 1) / 2; ++m) {
    uint8_t bytes[2];
    const size_t n = fivedx::io::gp8403Range10V(bytes);
    if (!i2cWrite(static_cast<uint8_t>(FIVEDX_DAC_ADDR_FIRST + m), bytes, n)) dac_error = true;
  }
#endif
#if FIVEDX_READY_PIN >= 0
  pinMode(FIVEDX_READY_PIN, INPUT);
#endif
  if (FIVEDX_ENABLE_PIN >= 0) {
    pinMode(FIVEDX_ENABLE_PIN, OUTPUT);
    digitalWrite(FIVEDX_ENABLE_PIN, LOW);
  }
  if (FIVEDX_STATUS_LED_PIN >= 0) pinMode(FIVEDX_STATUS_LED_PIN, OUTPUT);
}

void writeOutputs(uint32_t now_ms) {
  const float* out = guard.output();
#if FIVEDX_OUTPUT_PWM
  for (int i = 0; i < FIVEDX_AXES; ++i) {
    const uint32_t duty = fivedx::io::pwmDuty(fivedx::io::strokeFraction(out[i], kStroke[i]), FIVEDX_PWM_DUTY_MIN, FIVEDX_PWM_DUTY_MAX);
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcWrite(kOutputPins[i], duty);
#else
    ledcWrite(i, duty);
#endif
  }
#endif
#if FIVEDX_OUTPUT_VALVES
  for (int i = 0; i < FIVEDX_AXES; ++i) {
    const bool on = fivedx::io::valveOn(out[i], kStroke[i]);
    digitalWrite(kOutputPins[i], on == static_cast<bool>(FIVEDX_VALVE_ACTIVE_HIGH) ? HIGH : LOW);
  }
#endif
#if FIVEDX_OUTPUT_DAC
  // At most two channels a millisecond: those whose code changed, and every channel again every 100 ms.
  const bool refresh = now_ms - dac_refresh_ms >= 100;
  if (refresh) dac_refresh_ms = now_ms;
  for (int written = 0, tried = 0; written < 2 && tried < FIVEDX_AXES; ++tried) {
    const int i = dac_next;
    dac_next = (dac_next + 1) % FIVEDX_AXES;
    const uint16_t code = fivedx::io::dacCode(fivedx::io::strokeFraction(out[i], kStroke[i]), FIVEDX_DAC_CODE_RETRACTED,
                                            FIVEDX_DAC_CODE_EXTENDED);
    if (code == dac_sent[i] && !refresh) continue;
    uint8_t bytes[3];
    const size_t n = fivedx::io::gp8403Channel(fivedx::io::dacChannel(i), code, bytes);
    if (i2cWrite(fivedx::io::dacAddress(i, FIVEDX_DAC_ADDR_FIRST), bytes, n)) {
      dac_sent[i] = code;
    } else {
      dac_error = true;
    }
    ++written;
  }
  if (dac_error) guard.inputFault(fivedx::kFaultOutput);  // a DAC that does not answer: its actuator gets no set-point
#else
  (void)now_ms;
#endif
  if (FIVEDX_ENABLE_PIN >= 0) {
    // Drives stay enabled while parking (controlled return); disabled on e-stop or output fault.
    bool enable = guard.state() != fivedx::DeviceState::Fault && guard.state() != fivedx::DeviceState::Boot;
    digitalWrite(FIVEDX_ENABLE_PIN, enable ? HIGH : LOW);
  }
}

void sendStatus(uint32_t now_ms) {
  fivedx::Status st;
  guard.makeStatus(now_ms, st);
#if FIVEDX_FEEDBACK
  for (int i = 0; i < FIVEDX_AXES; ++i) {  // the measured positions (bit "measured" in st.capabilities)
    const float v = sensors[i].have() ? sensors[i].um() : guard.output()[i];
    st.positions_um[i] = static_cast<int32_t>(v + 0.5f);
  }
#endif
  uint8_t pkt[fivedx::kStatusSize];
  fivedx::encodeStatus(st, pkt);
  if (peer_is_serial) {
    uint8_t framed[fivedx::kStatusSize + fivedx::kStatusSize / 254 + 2];
    size_t n = fivedx::cobsEncode(pkt, sizeof(pkt), framed);
    framed[n++] = 0;
    Serial.write(framed, n);
  } else if (network_up && peer_port != 0) {
    udp.beginPacket(peer_ip, peer_port);
    udp.write(pkt, sizeof(pkt));
    udp.endPacket();
  }
  last_status_ms = now_ms;
}

void pollUdp(uint32_t now_ms) {
  if (!network_up) return;
  int size;
  while ((size = udp.parsePacket()) > 0) {
    uint8_t buf[96];
    int n = udp.read(buf, sizeof(buf));
    if (guard.handle(buf, n > 0 ? static_cast<size_t>(n) : 0, now_ms)) {
      peer_ip = udp.remoteIP();
      peer_port = udp.remotePort();
      peer_is_serial = false;
      sendStatus(now_ms);
    }
  }
}

void pollSerial(uint32_t now_ms) {
  while (Serial.available() > 0) {
    int c = Serial.read();
    if (c < 0) break;
    if (c == 0) {  // frame delimiter
      uint8_t decoded[sizeof(serial_buf)];
      size_t len = 0;
      bool ok = fivedx::cobsDecode(serial_buf, serial_len, decoded, len);
      serial_len = 0;
      if (ok && guard.handle(decoded, len, now_ms)) {
        peer_is_serial = true;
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
    case fivedx::DeviceState::Fault: on = (now_ms / 100) % 2; break;           // fast blink: fault
    case fivedx::DeviceState::Parking:
    case fivedx::DeviceState::Parked: on = (now_ms / 500) % 2; break;          // slow blink: parked
    default: on = (now_ms / 1000) % 10 == 0; break;                            // short pulse: idle
  }
  digitalWrite(FIVEDX_STATUS_LED_PIN, on ? HIGH : LOW);
}

#endif  // FIVEDX_HAS_ACTUATORS

// ================================================================================ effects node
#if FIVEDX_FX

#if FIVEDX_HAS_ACTUATORS
// A pin of the effects outputs must not be one the platform side uses.
constexpr bool pinFree(int pin) { return !motionPinUsed(pin); }
#if FIVEDX_HAS_DMX
static_assert(pinFree(FIVEDX_DMX_TX_PIN), "FIVEDX_DMX_TX_PIN is already used by the platform outputs: choose a free pin in config.h");
static_assert(FIVEDX_DMX_DE_PIN < 0 || pinFree(FIVEDX_DMX_DE_PIN), "FIVEDX_DMX_DE_PIN is already used by the platform outputs");
#endif
#if FIVEDX_HAS_AUDIO
static_assert(pinFree(FIVEDX_I2S_BCK_PIN) && pinFree(FIVEDX_I2S_WS_PIN) && pinFree(FIVEDX_I2S_DOUT_PIN),
              "an I2S pin is already used by the platform outputs: set FIVEDX_I2S_BCK_PIN / _WS_PIN / _DOUT_PIN to free pins");
#endif
#endif

#if FIVEDX_HAS_INPUTS
// Seat buttons: each on a pin of its own that nothing else uses.
static_assert(FIVEDX_INPUT_COUNT <= fivedx::fx::kMaxInputs, "FIVEDX_INPUT_COUNT: at most 8 seat buttons");
constexpr int kInputPins[] = FIVEDX_INPUT_PINS;
static_assert(static_cast<int>(sizeof(kInputPins) / sizeof(kInputPins[0])) >= FIVEDX_INPUT_COUNT,
              "FIVEDX_INPUT_PINS lists fewer pins than FIVEDX_INPUT_COUNT");
constexpr bool otherwiseUsed(int pin) {
  return false
#if FIVEDX_HAS_ACTUATORS
         || !pinFree(pin)
#endif
#if FIVEDX_HAS_DMX
         || pin == FIVEDX_DMX_TX_PIN || pin == FIVEDX_DMX_DE_PIN
#endif
#if FIVEDX_HAS_AUDIO
         || pin == FIVEDX_I2S_BCK_PIN || pin == FIVEDX_I2S_WS_PIN || pin == FIVEDX_I2S_DOUT_PIN
#endif
#if FIVEDX_NET_ETHERNET  // the LAN8720's lines: its clock, power, management and the fixed RMII pins
         || pin == 0 || pin == FIVEDX_ETH_PHY_POWER || pin == FIVEDX_ETH_PHY_MDC || pin == FIVEDX_ETH_PHY_MDIO || pin == 19 ||
         pin == 21 || pin == 22 || pin == 25 || pin == 26 || pin == 27
#endif
      ;
}
constexpr bool inputApart(int pin, int k) { return k < 0 || (kInputPins[k] != pin && inputApart(pin, k - 1)); }
constexpr bool inputPinsFree(int k = FIVEDX_INPUT_COUNT - 1) {
  return k < 0 || (!otherwiseUsed(kInputPins[k]) && inputApart(kInputPins[k], k - 1) && inputPinsFree(k - 1));
}
static_assert(inputPinsFree(), "FIVEDX_INPUT_PINS: a seat-button pin is used twice, or already by the platform outputs, DMX, I2S or Ethernet");
#endif

fivedx::fx::Config makeFxConfig() {
  fivedx::fx::Config c;
  c.node_id = FIVEDX_PLATFORM_ID;
  c.has_actuators = FIVEDX_HAS_ACTUATORS;
  c.dmx_ports = FIVEDX_HAS_DMX ? 1 : 0;
  c.audio_channels = FIVEDX_HAS_AUDIO ? FIVEDX_AUDIO_CHANNELS : 0;
  c.audio_rate_hz = FIVEDX_AUDIO_RATE_HZ;
  c.audio_target_ms = FIVEDX_AUDIO_BUFFER_MS;
  c.audio_output_ms = 25;  // four DMA buffers of 8 ms: about three of them queued on average
  c.dmx_refresh_hz = FIVEDX_DMX_REFRESH_HZ;
  c.inputs = FIVEDX_INPUT_COUNT;
  return c;
}

fivedx::fx::Node fx_node(makeFxConfig());
SemaphoreHandle_t fx_mutex = nullptr;  // every call into fx_node holds it
WiFiUDP fx_udp;
volatile bool fx_inhibit = false;      // written by loop(): emergency-stop input active

struct FxLock {
  FxLock() { xSemaphoreTake(fx_mutex, portMAX_DELAY); }
  ~FxLock() { xSemaphoreGive(fx_mutex); }
};

#if FIVEDX_HAS_INPUTS
// Seat buttons: read here, debounced and reported by the node (fivedx_fx).
IPAddress fx_peer_ip;         // the controller that last said HELLO: the buttons are reported to it
uint16_t fx_peer_port = 0;
uint32_t fx_peer_ms = 0;
bool fx_peer_known = false;

void setupInputs() {
  for (int k = 0; k < FIVEDX_INPUT_COUNT; ++k) pinMode(kInputPins[k], FIVEDX_INPUT_ACTIVE_LOW ? INPUT_PULLUP : INPUT);
}

uint8_t readInputs() {
  uint8_t bits = 0;
  for (int k = 0; k < FIVEDX_INPUT_COUNT; ++k) {
    const bool high = digitalRead(kInputPins[k]) == HIGH;
    if (high != static_cast<bool>(FIVEDX_INPUT_ACTIVE_LOW)) bits = static_cast<uint8_t>(bits | (1u << k));
  }
  return bits;
}
#endif

#if FIVEDX_HAS_DMX
const uart_port_t kDmxUart = UART_NUM_1;

void setupDmx() {
  uart_config_t cfg = {};
  cfg.baud_rate = 250000;
  cfg.data_bits = UART_DATA_8_BITS;
  cfg.parity = UART_PARITY_DISABLE;
  cfg.stop_bits = UART_STOP_BITS_2;
  cfg.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
  cfg.source_clk = UART_SCLK_APB;
  uart_param_config(kDmxUart, &cfg);
  uart_set_pin(kDmxUart, FIVEDX_DMX_TX_PIN, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
  uart_driver_install(kDmxUart, 256, 1024, 0, nullptr, 0);  // the transmit buffer holds a whole frame: writes do not block
  if (FIVEDX_DMX_DE_PIN >= 0) {
    pinMode(FIVEDX_DMX_DE_PIN, OUTPUT);
    digitalWrite(FIVEDX_DMX_DE_PIN, HIGH);  // transceiver always driving: this node only sends
  }
}

// One DMX512 frame: BREAK (line low, 180 us), MARK AFTER BREAK (20 us), start code 0, the slots.
void sendDmxFrame() {
  static uint8_t frame[1 + fivedx::fx::kSlots];
  int slots;
  {
    FxLock lock;
    slots = fx_node.dmxSlots(0);
    frame[0] = 0;
    memcpy(frame + 1, fx_node.dmxFrame(0), static_cast<size_t>(slots));
  }
  uart_wait_tx_done(kDmxUart, pdMS_TO_TICKS(30));         // the previous frame has left the line
  uart_set_line_inverse(kDmxUart, UART_SIGNAL_TXD_INV);    // idle line inverted = low: BREAK
  delayMicroseconds(180);
  uart_set_line_inverse(kDmxUart, UART_SIGNAL_INV_DISABLE);
  delayMicroseconds(20);                                   // MARK AFTER BREAK
  uart_write_bytes(kDmxUart, reinterpret_cast<const char*>(frame), static_cast<size_t>(1 + slots));
}
#endif  // FIVEDX_HAS_DMX

#if FIVEDX_HAS_AUDIO
const i2s_port_t kI2s = I2S_NUM_0;
constexpr size_t kAudioBlock = 32;  // frames of the 4 kHz stream per step: 8 ms

void setupAudio() {
  i2s_config_t cfg = {};
  cfg.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_TX);
  cfg.sample_rate = FIVEDX_AUDIO_RATE_HZ * FIVEDX_AUDIO_UPSAMPLE;
  cfg.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
  cfg.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
  cfg.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  cfg.intr_alloc_flags = 0;
  cfg.dma_buf_count = 4;
  cfg.dma_buf_len = static_cast<int>(kAudioBlock * FIVEDX_AUDIO_UPSAMPLE);
  cfg.use_apll = false;
  cfg.tx_desc_auto_clear = true;  // silence, not a repeated buffer, if the task were ever late
  i2s_driver_install(kI2s, &cfg, 0, nullptr);
  i2s_pin_config_t pins = {};
  pins.mck_io_num = I2S_PIN_NO_CHANGE;  // no master clock output (it would land on GPIO0, the Ethernet clock)
  pins.bck_io_num = FIVEDX_I2S_BCK_PIN;
  pins.ws_io_num = FIVEDX_I2S_WS_PIN;
  pins.data_out_num = FIVEDX_I2S_DOUT_PIN;
  pins.data_in_num = I2S_PIN_NO_CHANGE;
  i2s_set_pin(kI2s, &pins);
  i2s_zero_dma_buffer(kI2s);
}

// The DAC sets the pace: i2s_write() blocks until the previous block has been taken.
void audioTask(void*) {
  static int16_t in[kAudioBlock * FIVEDX_AUDIO_CHANNELS];
  static int16_t out[kAudioBlock * FIVEDX_AUDIO_UPSAMPLE * 2];
  fivedx::fx::Upsampler up(FIVEDX_AUDIO_UPSAMPLE, FIVEDX_AUDIO_CHANNELS);
  for (;;) {
    {
      FxLock lock;
      fx_node.readAudio(in, kAudioBlock);
    }
    up.process(in, kAudioBlock, out);
    size_t written = 0;
    i2s_write(kI2s, out, sizeof(out), &written, portMAX_DELAY);
  }
}
#endif  // FIVEDX_HAS_AUDIO

// Network side of the effects, time-outs and the DMX refresh.
void fxTask(void*) {
  static uint8_t buf[fivedx::fx::kMaxPacket + 8];
#if FIVEDX_HAS_DMX
  uint32_t next_dmx_ms = millis();
#endif
  for (;;) {
    const uint32_t now_ms = millis();
    while (network_up && fx_udp.parsePacket() > 0) {
      const int n = fx_udp.read(buf, sizeof(buf));
      uint8_t info[fivedx::fx::kInfoSize];
      size_t info_len = 0;
      {
        FxLock lock;
        if (fx_node.handle(buf, n > 0 ? static_cast<size_t>(n) : 0, now_ms)) info_len = fx_node.makeInfo(now_ms, info);
      }
      if (info_len > 0) {  // a HELLO: tell the controller what this node has
        fx_udp.beginPacket(fx_udp.remoteIP(), fx_udp.remotePort());
        fx_udp.write(info, info_len);
        fx_udp.endPacket();
#if FIVEDX_HAS_INPUTS
        fx_peer_ip = fx_udp.remoteIP();
        fx_peer_port = fx_udp.remotePort();
        fx_peer_ms = now_ms;
        fx_peer_known = true;
#endif
      }
    }
    {
      FxLock lock;
      fx_node.setInhibit(fx_inhibit);
      fx_node.update(now_ms);
    }
#if FIVEDX_HAS_INPUTS
    {
      uint8_t report[fivedx::fx::kInputSize];
      size_t report_len = 0;
      const uint8_t levels = readInputs();
      {
        FxLock lock;
        fx_node.setInputs(levels, now_ms);
        report_len = fx_node.makeInput(now_ms, report);
      }
      // only to a controller that has been heard of in the last five seconds
      if (report_len > 0 && network_up && fx_peer_known && static_cast<uint32_t>(now_ms - fx_peer_ms) < 5000) {
        fx_udp.beginPacket(fx_peer_ip, fx_peer_port);
        fx_udp.write(report, report_len);
        fx_udp.endPacket();
      }
    }
#endif
#if FIVEDX_HAS_DMX
    if (static_cast<int32_t>(now_ms - next_dmx_ms) >= 0) {
      next_dmx_ms += 1000 / FIVEDX_DMX_REFRESH_HZ;
      if (static_cast<int32_t>(now_ms - next_dmx_ms) > 100) next_dmx_ms = now_ms;
      sendDmxFrame();
    }
#endif
    vTaskDelay(1);
  }
}

void setupEffects() {
  fx_mutex = xSemaphoreCreateMutex();
#if FIVEDX_HAS_DMX
  setupDmx();
#endif
#if FIVEDX_HAS_AUDIO
  setupAudio();
#endif
#if FIVEDX_HAS_INPUTS
  setupInputs();
#endif
  if (network_up) fx_udp.begin(FIVEDX_FX_UDP_PORT);
  // Core 0, beside the network stack; the motion loop has core 1 to itself.
  xTaskCreatePinnedToCore(fxTask, "fivedx-fx", 6144, nullptr, 2, nullptr, 0);
#if FIVEDX_HAS_AUDIO
  xTaskCreatePinnedToCore(audioTask, "fivedx-audio", 4096, nullptr, 3, nullptr, 0);
#endif
}

#endif  // FIVEDX_FX

void setupNetwork() {
  IPAddress ip(FIVEDX_IP), gateway(FIVEDX_GATEWAY), subnet(FIVEDX_SUBNET);
#if FIVEDX_NET_ETHERNET
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ETH.begin(ETH_PHY_LAN8720, FIVEDX_ETH_PHY_ADDR, FIVEDX_ETH_PHY_MDC, FIVEDX_ETH_PHY_MDIO, FIVEDX_ETH_PHY_POWER,
            ETH_CLOCK_GPIO0_IN);
#else
  ETH.begin(FIVEDX_ETH_PHY_ADDR, FIVEDX_ETH_PHY_POWER, FIVEDX_ETH_PHY_MDC, FIVEDX_ETH_PHY_MDIO, ETH_PHY_LAN8720,
            ETH_CLOCK_GPIO0_IN);
#endif
  ETH.config(ip, gateway, subnet);
  network_up = true;
#elif FIVEDX_NET_WIFI
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // power save adds tens of milliseconds of latency
  WiFi.config(ip, gateway, subnet);
  WiFi.begin(FIVEDX_WIFI_SSID, FIVEDX_WIFI_PASSWORD);
  network_up = true;
#endif
#if FIVEDX_HAS_ACTUATORS
  if (network_up) udp.begin(FIVEDX_UDP_PORT);
#endif
}

}  // namespace

void setup() {
  Serial.begin(FIVEDX_SERIAL_BAUD);
  if (FIVEDX_ESTOP_PIN >= 0) pinMode(FIVEDX_ESTOP_PIN, INPUT_PULLUP);
#if FIVEDX_HAS_ACTUATORS
  setupOutputs();
  writeOutputs(0);  // park position, drives disabled until the first valid command
#endif
  setupNetwork();
#if FIVEDX_FX
  setupEffects();
#endif
  enableLoopWDT();  // hardware watchdog: a hung loop resets the chip (drives must fail safe on signal loss)
#if FIVEDX_HAS_ACTUATORS
  last_update_us = micros();
#endif
}

void loop() {
  feedLoopWDT();
  const bool estop = FIVEDX_ESTOP_PIN >= 0 && digitalRead(FIVEDX_ESTOP_PIN) == LOW;
#if FIVEDX_FX
  fx_inhibit = estop;  // the effects tasks black out and fall silent while the emergency stop is active
#endif
#if FIVEDX_HAS_ACTUATORS
  const uint32_t now_ms = millis();
  pollUdp(now_ms);
  pollSerial(now_ms);
  if (FIVEDX_ESTOP_PIN >= 0) guard.setEstop(estop);
  const uint32_t now_us = micros();
  const uint32_t elapsed = now_us - last_update_us;
#if FIVEDX_FEEDBACK
  pollFeedback(now_us);
#endif
#if FIVEDX_READY_PIN >= 0
  pollReady(now_ms);
#endif
  if (elapsed >= 1000) {
    guard.update(now_ms, elapsed / 1e6f);
    last_update_us = now_us;
    writeOutputs(now_ms);
  }
  if (now_ms - last_status_ms >= 100) sendStatus(now_ms);  // keep-alive status when idle
  updateLed(now_ms);
#else
  (void)estop;
  delay(5);  // an effects-only node: everything happens in the effects tasks
#endif
}
