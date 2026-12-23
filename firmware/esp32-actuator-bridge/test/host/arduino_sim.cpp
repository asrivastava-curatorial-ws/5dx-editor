// The Arduino firmware (src/main_arduino.cpp) as a program for this PC: its USB port is a
// pseudo-terminal that the Motion Controller opens like a real board's port
// (serial:///dev/pts/N?board=arduino), its servos are numbers this program prints. For tests without
// hardware - integration/run_arduino_integration.py uses it. Linux only.
//
//   arduino_sim [--boot mega|uno|none] [--baud 250000] [--link PATH] [--no-shield]
//
// Built with -DFIVEDX_PCA9685=1, the servos are on a modelled PCA9685 shield (Wire.h): the pulses printed
// are those its registers make at 25 MHz; --no-shield leaves the I2C bus empty (no answer).
//
// What it copies from the boards, because the Motion Controller has to cope with it:
//   --boot mega   (default) opening the port restarts the board; for 1 s the boot loader listens, and a
//                 byte that arrives then keeps it from ever starting the firmware (Mega 2560)
//   --boot uno    opening the port restarts the board; what arrives in the first 0.5 s is lost (UNO, Nano)
//   --boot none   opening the port restarts nothing (Leonardo, Micro), and any speed will do
//   --baud N      the firmware's speed: at another one the board hears, and says, nonsense
// SIGUSR1 presses the emergency-stop input (pin 8 in this build), SIGUSR2 lets it go.
//
// It prints, with the milliseconds since it was started:
//   arduino_sim: port /dev/pts/N ...     once, first
//   event T power-up | reset | started | hung | first-byte | wrong-speed N | estop 0|1
//   pulse T US1 US2 US3 US4 US5 US6      whenever a servo's pulse changes (0: no pulses on that pin)
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

#include <string>
#include <vector>

#include "Arduino.h"
#include "Servo.h"
#include "Wire.h"
#include "config_arduino.h"

void setup();
void loop();
#if defined(__linux__)
int portSpeed(int fd);  // arduino_sim_speed.cpp
#else
int portSpeed(int) { return 0; }
#endif

namespace {

enum class Boot { None, Uno, Mega };

int g_master = -1;
Boot g_boot = Boot::Mega;
int g_baud = 250000;
std::string g_link;
uint64_t g_t0_us = 0;       // when the first process was started (the times that are printed)
uint64_t g_start_us = 0;    // when the firmware was started (millis() and micros())
bool g_open = false;        // a program has the port open
bool g_first_byte = false;
bool g_wrong_speed = false;
volatile sig_atomic_t g_estop = 0;
bool g_shield = true;  // with FIVEDX_PCA9685: --no-shield leaves the I2C bus empty
volatile sig_atomic_t g_quit = 0;
uint8_t g_rx[512];
size_t g_rx_len = 0, g_rx_pos = 0;

struct ServoState {
  int pin = -1;
  int us = 1500;  // the library's pulse before the first writeMicroseconds()
};
ServoState g_servos[12];
int g_servo_count = 0;

uint64_t nowUs() {
  timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return static_cast<uint64_t>(ts.tv_sec) * 1000000u + static_cast<uint64_t>(ts.tv_nsec) / 1000u;
}

unsigned long stampMs() { return static_cast<unsigned long>((nowUs() - g_t0_us) / 1000u); }

void event(const char* what) {
  printf("event %lu %s\n", stampMs(), what);
  fflush(stdout);
}

bool portOpen() {  // a pseudo-terminal's master side reports "hung up" while nothing has the other side open
  pollfd p{g_master, 0, 0};
  return poll(&p, 1, 0) >= 0 && (p.revents & POLLHUP) == 0;
}

uint8_t garble(uint8_t b) { return static_cast<uint8_t>((b * 167u + 13u) | 0x80u); }  // never the 0 that ends a frame

// Bytes from the port into g_rx; at the wrong speed they arrive as nonsense.
void fill() {
  if (g_rx_pos < g_rx_len) return;
  g_rx_pos = g_rx_len = 0;
  const ssize_t n = read(g_master, g_rx, sizeof(g_rx));  // nothing there, or the port is closed: -1
  if (n <= 0) return;
  g_rx_len = static_cast<size_t>(n);
  const int speed = portSpeed(g_master);
  const bool wrong = g_boot != Boot::None && speed != 0 && speed != g_baud;
  if (wrong && !g_wrong_speed) {
    char text[40];
    snprintf(text, sizeof(text), "wrong-speed %d", speed);
    event(text);
  }
  g_wrong_speed = wrong;
  if (wrong)
    for (size_t i = 0; i < g_rx_len; ++i) g_rx[i] = garble(g_rx[i]);
}

void removeLink() {
  if (!g_link.empty()) unlink(g_link.c_str());
}

void onSignal(int sig) {
  if (sig == SIGUSR1) g_estop = 1;
  else if (sig == SIGUSR2) g_estop = 0;
  else g_quit = 1;
}

// The board is restarted: this program starts itself again with the port it has, so that the firmware
// begins as it does after a reset - with nothing left of what it knew.
[[noreturn]] void restart() {
  const std::string fd = std::to_string(g_master), baud = std::to_string(g_baud), t0 = std::to_string(g_t0_us);
  const char* boot = g_boot == Boot::Mega ? "mega" : "uno";
  std::vector<const char*> args = {"arduino_sim", "--boot", boot, "--baud", baud.c_str(), "--resume", fd.c_str(), "--t0", t0.c_str()};
  if (g_estop) args.push_back("--estop");
  if (!g_shield) args.push_back("--no-shield");
  if (!g_link.empty()) {
    args.push_back("--link");
    args.push_back(g_link.c_str());
  }
  args.push_back(nullptr);
  fflush(stdout);
  execv("/proc/self/exe", const_cast<char* const*>(args.data()));
  perror("arduino_sim: restart");
  _exit(1);
}

// After a reset the boot loader listens before it starts the firmware. Returns false if it was disturbed
// (Mega): then the firmware never starts, until the next reset.
bool bootLoader() {
  const uint64_t until = nowUs() + (g_boot == Boot::Mega ? 1000000u : 500000u);
  while (nowUs() < until && !g_quit) {
    uint8_t junk[256];
    if (read(g_master, junk, sizeof(junk)) > 0 && g_boot == Boot::Mega) return false;
    usleep(500);
  }
  return true;
}

void reportPulses(bool force) {
  static int shown[6] = {-1, -1, -1, -1, -1, -1};
  int now[6];
  bool changed = force;
  for (int i = 0; i < 6; ++i) {
#if FIVEDX_PCA9685
    static const int channels[] = FIVEDX_PCA9685_CHANNELS;
    now[i] = i < FIVEDX_AXES ? hostsim::pcaPulse(channels[i]) : 0;
#else
    now[i] = i < g_servo_count && g_servos[i].pin >= 0 ? g_servos[i].us : 0;
#endif
    changed = changed || now[i] != shown[i];
  }
  if (!changed) return;
  memcpy(shown, now, sizeof(shown));
  printf("pulse %lu %d %d %d %d %d %d\n", stampMs(), now[0], now[1], now[2], now[3], now[4], now[5]);
  fflush(stdout);
}

}  // namespace

// ------------------------------------------------------------------ the Arduino API (arduino_host/)
HostSerial Serial;

void pinMode(uint8_t, uint8_t) {}
void digitalWrite(uint8_t, uint8_t) {}
int digitalRead(uint8_t pin) { return pin == 8 && g_estop ? LOW : HIGH; }  // the e-stop input: LOW = active
uint32_t millis() { return static_cast<uint32_t>((nowUs() - g_start_us) / 1000u); }
uint32_t micros() { return static_cast<uint32_t>(nowUs() - g_start_us); }

void HostSerial::begin(unsigned long) {}
int HostSerial::available() {
  fill();
  return static_cast<int>(g_rx_len - g_rx_pos);
}
int HostSerial::read() {
  fill();
  if (g_rx_pos >= g_rx_len) return -1;
  if (!g_first_byte) {
    g_first_byte = true;
    event("first-byte");
  }
  return g_rx[g_rx_pos++];
}
size_t HostSerial::write(const uint8_t* data, size_t n) {
  if (!g_open) return n;  // nobody listens: a board's bytes are gone then, too
  std::vector<uint8_t> out(data, data + n);
  if (g_wrong_speed)
    for (uint8_t& b : out) b = garble(b);
  size_t done = 0;
  while (done < n) {
    const ssize_t w = ::write(g_master, out.data() + done, n - done);
    if (w > 0) done += static_cast<size_t>(w);
    else if (w < 0 && errno == EAGAIN && portOpen()) usleep(200);  // the reader is behind: wait, as a UART does
    else break;
  }
  return n;
}

// ------------------------------------------------------------------ a PCA9685 on the I2C bus (Wire.h)
namespace {
uint8_t g_pca[256];                 // its registers; at power-up as the data sheet gives them
bool g_pca_reset = false;
uint8_t g_tx[40];
size_t g_tx_len = 0;
uint8_t g_tx_addr = 0;
void pcaPowerUp() {
  memset(g_pca, 0, sizeof(g_pca));
  g_pca[0x00] = 0x11;               // MODE1: asleep, answers the all-call address
  g_pca[0x01] = 0x04;               // MODE2: totem pole
  for (int ch = 0; ch < 16; ++ch) g_pca[0x06 + 4 * ch + 3] = 0x10;  // every output full off
  g_pca[0xFE] = 0x1E;               // 200 Hz
  g_pca_reset = true;
}
}  // namespace

TwoWire Wire;
void TwoWire::begin() { if (!g_pca_reset) pcaPowerUp(); }
void TwoWire::setClock(uint32_t) {}
void TwoWire::setWireTimeout(uint32_t, bool) {}
void TwoWire::beginTransmission(uint8_t address) { g_tx_addr = address; g_tx_len = 0; }
size_t TwoWire::write(uint8_t value) {
  if (g_tx_len >= sizeof(g_tx)) return 0;
  g_tx[g_tx_len++] = value;
  return 1;
}
uint8_t TwoWire::endTransmission() {
  if (!g_shield || g_tx_addr != FIVEDX_PCA9685_ADDRESS) return 2;
  if (g_tx_len == 0) return 0;
  unsigned reg = g_tx[0];
  for (size_t i = 1; i < g_tx_len; ++i) {
    if (reg == 0xFE && (g_pca[0x00] & 0x10) == 0) {
      // the prescaler is written only while asleep: the chip ignores it otherwise
    } else {
      g_pca[reg] = g_tx[i];
    }
    if ((g_pca[0x00] & 0x20) == 0) continue;  // no auto-increment: every byte goes to the same register
    reg = (reg + 1) & 0xFF;
  }
  return 0;
}
namespace hostsim {
int pcaPulse(int channel) {
  if (!g_shield || (g_pca[0x00] & 0x10) != 0) return 0;  // asleep: the oscillator stands still
  const uint8_t* r = &g_pca[0x06 + 4 * channel];
  if (r[3] & 0x10) return 0;                              // full off
  const int on = r[0] | ((r[1] & 0x0F) << 8), off = r[2] | ((r[3] & 0x0F) << 8);
  const int steps = (off - on + 4096) % 4096;
  return static_cast<int>((steps * (g_pca[0xFE] + 1) + 12) / 25);  // a step lasts (prescale + 1) / 25 MHz
}
}  // namespace hostsim

void delayMicroseconds(unsigned int us) { usleep(us); }

Servo::Servo() : index_(static_cast<uint8_t>(g_servo_count < 12 ? g_servo_count++ : 255)) {}
uint8_t Servo::attach(int pin) { return attach(pin, 544, 2400); }
uint8_t Servo::attach(int pin, int min, int max) {
  if (index_ < 12) {
    min_ = static_cast<int8_t>((544 - min) / 4);
    max_ = static_cast<int8_t>((2400 - max) / 4);
    g_servos[index_].pin = pin;
  }
  return index_;
}
void Servo::writeMicroseconds(int value) {
  if (index_ >= 12) return;
  const int lo = 544 - min_ * 4, hi = 2400 - max_ * 4;
  g_servos[index_].us = value < lo ? lo : (value > hi ? hi : value);
}
bool Servo::attached() { return index_ < 12 && g_servos[index_].pin >= 0; }

namespace hostsim {
int servoCount() { return g_servo_count; }
int servoPulse(int index) { return g_servos[index].us; }
int servoPin(int index) { return g_servos[index].pin; }
}  // namespace hostsim

// ------------------------------------------------------------------ the board around the firmware
int main(int argc, char** argv) {
  bool resumed = false;
  for (int i = 1; i < argc; ++i) {
    const std::string a = argv[i];
    const char* v = i + 1 < argc ? argv[i + 1] : "";
    if (a == "--boot") {
      const std::string b = v;
      g_boot = b == "none" ? Boot::None : (b == "uno" ? Boot::Uno : Boot::Mega);
      if (b != "none" && b != "uno" && b != "mega") {
        fprintf(stderr, "arduino_sim: --boot mega | uno | none\n");
        return 2;
      }
      ++i;
    } else if (a == "--baud") {
      g_baud = atoi(v);
      ++i;
    } else if (a == "--link") {
      g_link = v;
      ++i;
    } else if (a == "--resume") {
      g_master = atoi(v);
      resumed = true;
      ++i;
    } else if (a == "--t0") {
      g_t0_us = strtoull(v, nullptr, 10);
      ++i;
    } else if (a == "--estop") {
      g_estop = 1;
    } else if (a == "--no-shield") {
      g_shield = false;
    } else {
      fprintf(stderr, "usage: arduino_sim [--boot mega|uno|none] [--baud 250000] [--link PATH] [--no-shield]\n");
      return 2;
    }
  }
  struct sigaction sa;
  memset(&sa, 0, sizeof(sa));
  sa.sa_handler = onSignal;
  for (int sig : {SIGINT, SIGTERM, SIGUSR1, SIGUSR2}) sigaction(sig, &sa, nullptr);

  if (!resumed) {
    g_t0_us = nowUs();
    g_master = posix_openpt(O_RDWR | O_NOCTTY | O_NONBLOCK);
    if (g_master < 0 || grantpt(g_master) != 0 || unlockpt(g_master) != 0) {
      perror("arduino_sim: pseudo-terminal");
      return 1;
    }
    const char* name = ptsname(g_master);
    const int slave = name != nullptr ? open(name, O_RDWR | O_NOCTTY) : -1;
    if (slave < 0) {
      perror("arduino_sim: pseudo-terminal");
      return 1;
    }
    termios tio;  // bytes as they are until a program sets the port up itself; closing it leaves "hung up"
    tcgetattr(slave, &tio);
    cfmakeraw(&tio);
    tcsetattr(slave, TCSANOW, &tio);
    close(slave);
    if (!g_link.empty()) {
      unlink(g_link.c_str());
      if (symlink(name, g_link.c_str()) != 0) {
        perror("arduino_sim: --link");
        return 1;
      }
    }
    printf("arduino_sim: port %s  speed %d  boot %s\n", g_link.empty() ? name : g_link.c_str(), g_baud,
           g_boot == Boot::Mega ? "mega" : (g_boot == Boot::Uno ? "uno" : "none"));
    event("power-up");
  } else {
    g_open = true;
    event("reset");
    if (!bootLoader()) {
      event("hung");
      while (!g_quit) {  // stuck in the boot loader until the port is opened anew
        const bool open = portOpen();
        if (open && !g_open) restart();
        g_open = open;
        uint8_t junk[256];
        if (read(g_master, junk, sizeof(junk)) < 0) usleep(1000);
      }
      removeLink();
      return 0;
    }
    tcflush(g_master, TCIOFLUSH);
  }

  g_start_us = nowUs();
  setup();
  event("started");
  reportPulses(true);
  int estop_shown = -1;
  while (!g_quit) {
    loop();
    reportPulses(false);
    if (estop_shown != g_estop) {
      estop_shown = g_estop;
      event(estop_shown ? "estop 1" : "estop 0");
    }
    const bool open = portOpen();
    if (open && !g_open && g_boot != Boot::None) restart();
    g_open = open;
    usleep(200);
  }
  removeLink();
  return 0;
}
