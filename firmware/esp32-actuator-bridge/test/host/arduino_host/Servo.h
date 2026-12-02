// Host stand-in for the Arduino Servo library (1.x, its AVR part) as src/main_arduino.cpp uses it. It
// keeps the library's arithmetic: the limits given to attach() are stored in steps of 4 us around 544 and
// 2400 in a signed byte, and writeMicroseconds() holds a pulse within them. arduino_sim.cpp reads the
// pulses back.
#pragma once
#include <stdint.h>

class Servo {
 public:
  Servo();
  uint8_t attach(int pin);
  uint8_t attach(int pin, int min, int max);
  void writeMicroseconds(int value);
  bool attached();

 private:
  uint8_t index_;
  int8_t min_ = 0;
  int8_t max_ = 0;
};

namespace hostsim {
int servoCount();
int servoPulse(int index);  // microseconds, as the library would put it out
int servoPin(int index);    // -1: not attached (no pulses)
}  // namespace hostsim
