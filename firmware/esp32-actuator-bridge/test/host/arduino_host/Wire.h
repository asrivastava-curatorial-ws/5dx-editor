// Host stand-in for the Arduino AVR Wire (I2C) library as src/main_arduino.cpp uses it with
// FIVEDX_PCA9685. On the bus is a PCA9685 servo shield modelled by arduino_sim.cpp: its registers, its
// sleep bit, auto-increment and prescaler, so that the pulses it would put out can be read back.
#pragma once
#include <stddef.h>
#include <stdint.h>

#define WIRE_HAS_TIMEOUT 1

class TwoWire {
 public:
  void begin();
  void setClock(uint32_t hz);
  void setWireTimeout(uint32_t us, bool reset);
  void beginTransmission(uint8_t address);
  size_t write(uint8_t value);
  uint8_t endTransmission();  // 0: done; 2: no answer to the address (as the AVR library says it)
};
extern TwoWire Wire;

namespace hostsim {
int pcaPulse(int channel);  // microseconds, as the chip would put them out (0: no pulses)
}  // namespace hostsim
