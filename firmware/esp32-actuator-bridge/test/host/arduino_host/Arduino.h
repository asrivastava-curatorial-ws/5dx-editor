// Working host stand-ins for the Arduino API that src/main_arduino.cpp uses: with them the Arduino
// firmware runs as a program on this PC (arduino_sim.cpp), its USB port a pseudo-terminal. They are not
// the Arduino core: the real build uses it through PlatformIO.
#pragma once
#include <stddef.h>
#include <stdint.h>

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LED_BUILTIN 13

void pinMode(uint8_t pin, uint8_t mode);
void digitalWrite(uint8_t pin, uint8_t value);
int digitalRead(uint8_t pin);
uint32_t millis();  // 32 bits as on the board (unsigned long there)
uint32_t micros();
void delayMicroseconds(unsigned int us);

class HostSerial {
 public:
  void begin(unsigned long baud);
  int available();
  int read();
  size_t write(const uint8_t* data, size_t n);
};
extern HostSerial Serial;
