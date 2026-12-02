// Host unit tests for the portable link core (lib/fivedx_link). Build and run with:
//   make -C firmware/esp32-actuator-bridge/test/host
#include <stdio.h>
#include <string.h>

#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "fivedx_link.h"

using namespace fivedx;

static int g_failed = 0, g_checks = 0;
#define CHECK(cond)                                                     \
  do {                                                                  \
    ++g_checks;                                                         \
    if (!(cond)) {                                                      \
      ++g_failed;                                                       \
      fprintf(stderr, "%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #cond); \
    }                                                                   \
  } while (0)

static std::vector<uint8_t> unhex(const std::string& s) {
  std::vector<uint8_t> out;
  for (size_t i = 0; i + 1 < s.size(); i += 2) out.push_back(static_cast<uint8_t>(std::stoi(s.substr(i, 2), nullptr, 16)));
  return out;
}

static std::vector<uint8_t> cmdPacket(uint32_t seq, uint64_t ts_us, CommandState st = CommandState::Run,
                                      int32_t target = 1000, uint8_t pid = 1) {
  Command c;
  c.platform_id = pid;
  c.sequence = seq;
  c.timestamp_us = ts_us;
  c.state = st;
  c.flags = 1;
  for (int i = 0; i < kAxes; ++i) c.targets_um[i] = target;
  std::vector<uint8_t> buf(kCommandSize);
  encodeCommand(c, buf.data());
  return buf;
}

// The CRC bit by bit: what both table sizes of the core (256 entries; 16 on an Arduino) must give.
static uint32_t crcReference(const uint8_t* data, size_t len) {
  uint32_t crc = 0xFFFFFFFFu;
  for (size_t i = 0; i < len; ++i) {
    crc ^= data[i];
    for (int k = 0; k < 8; ++k) crc = (crc & 1) ? (0xEDB88320u ^ (crc >> 1)) : (crc >> 1);
  }
  return crc ^ 0xFFFFFFFFu;
}

static void test_crc() {
  uint8_t bytes[300];
  uint32_t x = 0x12345678u;
  for (size_t i = 0; i < sizeof(bytes); ++i) {  // every byte value, in no order
    x = x * 1664525u + 1013904223u;
    bytes[i] = i < 256 ? static_cast<uint8_t>(i) : static_cast<uint8_t>(x >> 24);
  }
  for (size_t len = 0; len <= sizeof(bytes); ++len) CHECK(crc32(bytes, len) == crcReference(bytes, len));
  CHECK(crc32(bytes, 0) == 0u);
  const char* s = "123456789";
  CHECK(crc32(reinterpret_cast<const uint8_t*>(s), 9) == 0xCBF43926u);  // CRC-32/ISO-HDLC check value
}

static void test_vectors(const char* path) {
  std::ifstream f(path);
  CHECK(f.good());
  std::string line;
  int commands = 0, statuses = 0, cobs = 0;
  while (std::getline(f, line)) {
    if (line.empty() || line[0] == '#') continue;
    std::istringstream ss(line);
    std::string kind, a, b;
    ss >> kind >> a >> b;
    if (kind == "command") {
      std::vector<uint8_t> raw = unhex(a);
      Command c;
      CHECK(decodeCommand(raw.data(), raw.size(), c) == DecodeResult::Ok);
      std::vector<uint8_t> again(kCommandSize);
      encodeCommand(c, again.data());
      CHECK(again == raw);  // byte-identical with the Python encoder
      if (commands == 0) {
        CHECK(c.platform_id == 7 && c.sequence == 123456 && c.timestamp_us == 1798000000123456ULL);
        CHECK(c.state == CommandState::Run && c.targets_um[3] == 299999 && c.targets_um[5] == 123456);
      } else if (commands == 1) {
        CHECK(c.platform_id == 250 && c.sequence == 0xFFFFFFFFu && c.state == CommandState::Park && c.flags == 0);
      } else {  // 1.1: a controller that drives three actuators says so
        CHECK(c.platform_id == 3 && c.flags == 0x31 && ((c.flags >> 4) & 7) == 3 && c.targets_um[2] == 300000 && c.targets_um[3] == 0);
      }
      ++commands;
    } else if (kind == "status") {
      std::vector<uint8_t> raw = unhex(a);
      Status st;
      CHECK(decodeStatus(raw.data(), raw.size(), st) == DecodeResult::Ok);
      if (statuses == 0) {
        CHECK(st.device_state == DeviceState::Running && st.faults == (kFaultTimeout | kFaultStale));
        CHECK(st.positions_um[5] == 600 && st.received == 1000 && st.timeouts == 5 && st.capabilities == 0);
      } else {  // 1.1: three actuators, measured, analog DAC, supply input; supply lost
        CHECK(st.device_state == DeviceState::Fault && st.faults == (kFaultSupply | kFaultOutput));
        CHECK(st.capabilities == (3 | kCapMeasured | kCapOutputDac | kCapSupplyInput) && st.positions_um[2] == 3000);
      }
      std::vector<uint8_t> again(kStatusSize);
      encodeStatus(st, again.data());
      CHECK(again == raw);
      ++statuses;
    } else if (kind == "cobs") {
      std::vector<uint8_t> in = unhex(a), expected = unhex(b);
      std::vector<uint8_t> out(in.size() + 8);
      size_t n = cobsEncode(in.data(), in.size(), out.data());
      out.resize(n);
      CHECK(out == expected);
      std::vector<uint8_t> back(in.size() + 8);
      size_t blen = 0;
      CHECK(cobsDecode(out.data(), out.size(), back.data(), blen));
      back.resize(blen);
      CHECK(back == in);
      ++cobs;
    }
  }
  CHECK(commands == 3 && statuses == 2 && cobs == 1);
}

static void test_decode_errors() {
  std::vector<uint8_t> p = cmdPacket(1, 1000);
  Command c;
  p[30] ^= 1;
  CHECK(decodeCommand(p.data(), p.size(), c) == DecodeResult::BadCrc);
  p = cmdPacket(1, 1000);
  CHECK(decodeCommand(p.data(), p.size() - 1, c) == DecodeResult::BadLength);
  p[0] = 'X';
  CHECK(decodeCommand(p.data(), p.size(), c) == DecodeResult::BadMagic);
}

static void test_cobs_long() {
  std::vector<uint8_t> in(600);
  for (size_t i = 0; i < in.size(); ++i) in[i] = static_cast<uint8_t>(i % 7 == 0 ? 0 : i);
  std::vector<uint8_t> enc(in.size() + in.size() / 254 + 2);
  size_t n = cobsEncode(in.data(), in.size(), enc.data());
  for (size_t i = 0; i < n; ++i) CHECK(enc[i] != 0);
  std::vector<uint8_t> dec(in.size() + 4);
  size_t dl = 0;
  CHECK(cobsDecode(enc.data(), n, dec.data(), dl));
  dec.resize(dl);
  CHECK(dec == in);
}

static void test_sequence() {
  SequenceTracker t;
  CHECK(t.accept(10) && t.accept(11) && !t.accept(11) && !t.accept(9));
  CHECK(t.accept(15) && t.lost() == 3 && t.duplicate() == 2);
  SequenceTracker w;
  CHECK(w.accept(0xFFFFFFFEu) && w.accept(0xFFFFFFFFu) && w.accept(0) && w.lost() == 0);
}

static void test_guard_run_clamp_dup_stale() {
  GuardConfig cfg;
  cfg.max_speed_um_s = 2000000;
  LinkGuard g(cfg);
  std::vector<uint8_t> p = cmdPacket(1, 1000000, CommandState::Run, 400000);
  CHECK(g.handle(p.data(), p.size(), 0));
  CHECK(g.state() == DeviceState::Running);
  CHECK(!g.handle(p.data(), p.size(), 1));  // duplicate delivery
  CHECK(g.sequence().duplicate() == 1 && g.stale() == 0);
  for (int k = 1; k <= 150; ++k) g.update(k, 0.001f);  // within the 200 ms watchdog
  CHECK(g.output()[0] > 299999.0f && g.output()[0] <= 300000.0f);  // clamped to the stroke
  std::vector<uint8_t> wrong = cmdPacket(2, 1151000, CommandState::Run, 1000, 9);
  CHECK(!g.handle(wrong.data(), wrong.size(), 151) && g.invalid() == 1);
  std::vector<uint8_t> next = cmdPacket(5, 1160000);
  CHECK(g.handle(next.data(), next.size(), 160) && g.sequence().lost() == 3);
  std::vector<uint8_t> stale = cmdPacket(6, 1170000);
  CHECK(!g.handle(stale.data(), stale.size(), 480) && g.stale() == 1);  // 310 ms behind the time base
}

// A board whose clock runs fast (the ceramic resonator of an Arduino UNO or Mega: up to 0.5 %) sees every
// command a little older than the one before. With the check for old commands it drops five in a row each
// time the difference has grown to stale_ms; the Arduino builds switch the check off (stale_ms = 0).
static void test_guard_fast_clock() {
  for (uint32_t stale_ms : {100u, 0u}) {
    GuardConfig cfg;
    cfg.stale_ms = stale_ms;
    LinkGuard g(cfg);
    uint32_t accepted = 0;
    for (uint32_t k = 0; k < 3000; ++k) {  // 30 s of commands at 100 Hz; the board counts 10.05 ms for each
      std::vector<uint8_t> p = cmdPacket(k + 1, 1000000ull + 10000ull * k);
      const uint32_t now_ms = static_cast<uint32_t>(k * 10.05);
      if (g.handle(p.data(), p.size(), now_ms)) ++accepted;
      g.update(now_ms, 0.01f);
    }
    if (stale_ms != 0) {
      CHECK(g.stale() == 5 && accepted == 2995);  // 150 ms of difference after 30 s: once past 100 ms
    } else {
      CHECK(g.stale() == 0 && accepted == 3000);
    }
    CHECK(g.faults() == kFaultNone && g.state() == DeviceState::Running);
  }
}

static void test_guard_timeout_park_reset() {
  GuardConfig cfg;
  cfg.timeout_ms = 100;
  cfg.park_speed_um_s = 1000000;
  LinkGuard g(cfg);
  std::vector<uint8_t> p = cmdPacket(1, 0, CommandState::Run, 250000);
  CHECK(g.handle(p.data(), p.size(), 0));
  for (int k = 1; k <= 400; ++k) g.update(k, 0.001f);
  CHECK((g.faults() & kFaultTimeout) != 0 && g.timeouts() == 1);
  CHECK(g.state() == DeviceState::Parked);
  CHECK(g.output()[0] > 149999.0f && g.output()[0] < 150001.0f);
  std::vector<uint8_t> run = cmdPacket(2, 400000, CommandState::Run, 10000);
  CHECK(g.handle(run.data(), run.size(), 400));
  CHECK(g.state() == DeviceState::Parked);  // latched until FAULT_RESET
  std::vector<uint8_t> reset = cmdPacket(3, 410000, CommandState::FaultReset);
  CHECK(g.handle(reset.data(), reset.size(), 410));
  CHECK(g.faults() == kFaultNone && g.state() == DeviceState::Idle);
}

static void test_guard_new_session() {
  // A controller is restarted while the board keeps running: its numbers start again from 1.
  GuardConfig cfg;
  cfg.timeout_ms = 100;
  cfg.park_speed_um_s = 1000000;
  LinkGuard g(cfg);
  for (uint32_t k = 0; k < 50; ++k) {  // the first session: 50 commands, 10 ms apart
    std::vector<uint8_t> p = cmdPacket(1000 + k, 1000ull * 10 * k, CommandState::Run, 200000);
    CHECK(g.handle(p.data(), p.size(), 10 * k));
    g.update(10 * k, 0.01f);
  }
  std::vector<uint8_t> old = cmdPacket(1020, 1000ull * 495, CommandState::Run, 1000);
  CHECK(!g.handle(old.data(), old.size(), 495));  // within the session an older number is still refused
  CHECK(g.sequence().duplicate() == 1);
  for (uint32_t ms = 491; ms <= 900; ++ms) g.update(ms, 0.001f);  // the controller is gone: TIMEOUT, parked
  CHECK((g.faults() & kFaultTimeout) != 0 && g.state() == DeviceState::Parked);
  std::vector<uint8_t> reset = cmdPacket(1, 1000ull * 900, CommandState::FaultReset);
  CHECK(g.handle(reset.data(), reset.size(), 900));  // the new session's first command, number 1
  CHECK(g.faults() == kFaultNone && g.state() == DeviceState::Idle);
  CHECK(g.sequence().last() == 1 && g.sequence().lost() == 0 && g.sequence().duplicate() == 1);
  std::vector<uint8_t> run = cmdPacket(2, 1000ull * 910, CommandState::Run, 100000);
  CHECK(g.handle(run.data(), run.size(), 910) && g.state() == DeviceState::Running);
  CHECK(!g.handle(run.data(), run.size(), 915));  // ... and inside it duplicates are refused as before
}

static void test_guard_estop_and_invalid_burst() {
  GuardConfig cfg;
  cfg.invalid_burst = 5;
  LinkGuard g(cfg);
  uint8_t junk[3] = {1, 2, 3};
  for (int i = 0; i < 5; ++i) g.handle(junk, sizeof(junk), i);
  CHECK((g.faults() & kFaultInvalidBurst) != 0);
  LinkGuard e(cfg);
  e.setEstop(true);
  e.update(1, 0.001f);
  CHECK(e.state() == DeviceState::Fault && (e.faults() & kFaultEstop) != 0);
  std::vector<uint8_t> reset = cmdPacket(1, 1000, CommandState::FaultReset);
  e.handle(reset.data(), reset.size(), 2);
  CHECK(e.faults() != kFaultNone);  // cannot reset while the e-stop input is active
}

static void test_guard_actuators_valves_inputs() {
  GuardConfig cfg;
  cfg.platform_id = 1;
  cfg.axes = 3;
  cfg.capabilities = kCapMeasured;
  LinkGuard g(cfg);
  std::vector<uint8_t> six = cmdPacket(1, 1000, CommandState::Run, 2000);  // flags without a count: six actuators
  CHECK(g.handle(six.data(), six.size(), 0));
  CHECK((g.faults() & kFaultConfig) != 0 && g.state() == DeviceState::Parking);
  Status st;
  g.makeStatus(5, st);
  CHECK(st.capabilities == (3 | kCapMeasured) && st.positions_um[3] == 0);

  LinkGuard ok(cfg);
  Command c;
  c.platform_id = 1;
  c.sequence = 1;
  c.timestamp_us = 1000;
  c.state = CommandState::Run;
  c.flags = 1 | (3 << 4);
  c.targets_um[0] = c.targets_um[1] = c.targets_um[2] = 100000;
  c.targets_um[3] = 99999;  // a slot the board does not drive: ignored
  std::vector<uint8_t> three(kCommandSize);
  encodeCommand(c, three.data());
  CHECK(ok.handle(three.data(), three.size(), 0) && ok.faults() == kFaultNone && ok.state() == DeviceState::Running);
  ok.update(1, 0.001f);
  CHECK(ok.output()[0] < 150000.0f && ok.output()[0] > 149000.0f);  // the default park 150000, slewing down

  GuardConfig vc;
  vc.platform_id = 1;
  vc.valves = true;
  LinkGuard v(vc);
  std::vector<uint8_t> up = cmdPacket(1, 1000, CommandState::Run, 300000);
  CHECK(v.handle(up.data(), up.size(), 0));
  v.update(1, 0.001f);
  CHECK(v.output()[0] == 300000.0f);  // a valve switches at once
  v.inputFault(kFaultSupply);
  CHECK(v.faults() == (kFaultSupply | kFaultOutput) && v.state() == DeviceState::Parking);
  v.update(2, 0.001f);
  CHECK(v.output()[0] < 300000.0f && v.output()[0] > 299000.0f);  // parking: slowly, at the park speed
  std::vector<uint8_t> reset = cmdPacket(2, 2000, CommandState::FaultReset);
  CHECK(v.handle(reset.data(), reset.size(), 3) && v.faults() == kFaultNone);

  GuardConfig bad;
  bad.axes = 9;
  LinkGuard b(bad);
  CHECK(b.faults() == kFaultConfig && b.config().axes == kAxes);
}

int main(int argc, char** argv) {
  const char* vectors = argc > 1 ? argv[1] : "../vectors.txt";
  test_crc();
  test_vectors(vectors);
  test_decode_errors();
  test_cobs_long();
  test_sequence();
  test_guard_run_clamp_dup_stale();
  test_guard_fast_clock();
  test_guard_timeout_park_reset();
  test_guard_new_session();
  test_guard_estop_and_invalid_burst();
  test_guard_actuators_valves_inputs();
  printf("%d checks, %d failed\n", g_checks, g_failed);
  return g_failed == 0 ? 0 : 1;
}
