# Host build of the portable cores (motion link, effects node) + unit tests, a compile check of the
# Arduino glue, a simulated effects node made of the firmware's own core, and the Arduino firmware as a
# program for this PC.
#   make -C firmware/esp32-actuator-bridge/test/host               build and run the unit tests
#   make -C firmware/esp32-actuator-bridge/test/host check-main    compile-check src/main.cpp (all build variants)
#   make -C firmware/esp32-actuator-bridge/test/host check-arduino compile-check src/main_arduino.cpp (its variants)
#   make -C firmware/esp32-actuator-bridge/test/host fxnode_sim    the effects node as a program for this PC (UDP)
#   make -C firmware/esp32-actuator-bridge/test/host arduino_sim   the Arduino firmware as a program for this PC
#                                                                  (its USB port: a pseudo-terminal; Linux)
CXX ?= g++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -Werror -pedantic
LIB := ../../lib/fivedx_link/src
FX := ../../lib/fivedx_fx/src
IO := ../../lib/fivedx_io/src
FW := ../..

.PHONY: all test check-main check-arduino clean
all: test check-main check-arduino fxnode_sim

test_link: test_link.cpp $(LIB)/fivedx_link.cpp $(LIB)/fivedx_link.h
	$(CXX) $(CXXFLAGS) -I$(LIB) -o $@ test_link.cpp $(LIB)/fivedx_link.cpp

test_fx: test_fx.cpp $(FX)/fivedx_fx.cpp $(FX)/fivedx_fx.h
	$(CXX) $(CXXFLAGS) -I$(FX) -o $@ test_fx.cpp $(FX)/fivedx_fx.cpp

test_io: test_io.cpp $(IO)/fivedx_io.cpp $(IO)/fivedx_io.h
	$(CXX) $(CXXFLAGS) -I$(IO) -o $@ test_io.cpp $(IO)/fivedx_io.cpp

fxnode_sim: fxnode_sim.cpp $(FX)/fivedx_fx.cpp $(FX)/fivedx_fx.h
	$(CXX) $(CXXFLAGS) -I$(FX) -o $@ fxnode_sim.cpp $(FX)/fivedx_fx.cpp

# The link core as an Arduino builds it: the CRC from 16 table entries instead of 256.
test_link_small: test_link.cpp $(LIB)/fivedx_link.cpp $(LIB)/fivedx_link.h
	$(CXX) $(CXXFLAGS) -DFIVEDX_CRC_SMALL=1 -I$(LIB) -o $@ test_link.cpp $(LIB)/fivedx_link.cpp

# src/main_arduino.cpp itself (as C++11, like the Arduino core builds it; an e-stop input on pin 8) with
# working stand-ins for the Arduino API and the Servo library (arduino_host/).
ARDUINO := -Iarduino_host -I$(LIB) -I$(FW)/include -DARDUINO=10819
arduino_sim: arduino_sim.cpp arduino_sim_speed.cpp arduino_host/Arduino.h arduino_host/Servo.h $(FW)/src/main_arduino.cpp \
		$(FW)/include/config_arduino.h $(LIB)/fivedx_link.cpp $(LIB)/fivedx_link.h
	$(CXX) -std=gnu++11 -O2 -Wall -Wextra -Werror -pedantic $(ARDUINO) -DFIVEDX_ESTOP_PIN=8 -c -o arduino_main.o $(FW)/src/main_arduino.cpp
	$(CXX) $(CXXFLAGS) -DFIVEDX_CRC_SMALL=1 $(ARDUINO) -o $@ arduino_sim.cpp arduino_sim_speed.cpp arduino_main.o $(LIB)/fivedx_link.cpp

test: test_link test_link_small test_fx test_io
	./test_link ../vectors.txt
	./test_link_small ../vectors.txt
	./test_fx ../fx_vectors.txt
	./test_io

# as C++11, like the Arduino-ESP32 core 2.x that platformio.ini names (its builder passes -std=gnu++11)
CHECK := $(CXX) -std=gnu++11 -Wall -Wextra -Werror -fsyntax-only -Iarduino_stubs -I$(LIB) -I$(FX) -I$(IO) -I$(FW)/include -x c++ $(FW)/src/main.cpp
FX_ONLY := -DFIVEDX_HAS_ACTUATORS=0 -DFIVEDX_HAS_DMX=1 -DFIVEDX_HAS_AUDIO=1
ALL_IN_ONE := -DFIVEDX_HAS_DMX=1 -DFIVEDX_HAS_AUDIO=1 -DFIVEDX_I2S_BCK_PIN=26 -DFIVEDX_I2S_WS_PIN=25 -DFIVEDX_I2S_DOUT_PIN=27

# Every build variant of platformio.ini, against stand-ins for the Arduino-ESP32 / ESP-IDF headers.
check-main:
	$(CHECK)
	$(CHECK) -DESP_ARDUINO_VERSION_MAJOR=3
	$(CHECK) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=1
	$(CHECK) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=0
	$(CHECK) -DFIVEDX_HAS_DMX=1
	$(CHECK) $(FX_ONLY)
	$(CHECK) $(FX_ONLY) -DESP_ARDUINO_VERSION_MAJOR=3
	$(CHECK) $(FX_ONLY) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=1 -DFIVEDX_AUDIO_BUFFER_MS=200
	$(CHECK) -DFIVEDX_HAS_ACTUATORS=0 -DFIVEDX_HAS_DMX=1
	$(CHECK) -DFIVEDX_HAS_ACTUATORS=0 -DFIVEDX_HAS_AUDIO=1
	$(CHECK) $(ALL_IN_ONE) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=1
	$(CHECK) -DFIVEDX_INPUT_COUNT=4
	$(CHECK) -DFIVEDX_NET_ETHERNET=1 -DFIVEDX_NET_WIFI=0 -DFIVEDX_INPUT_COUNT=2
	$(CHECK) $(FX_ONLY) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=1 -DFIVEDX_INPUT_COUNT=8 -DFIVEDX_INPUT_PINS='{13,16,21,22,23,25,26,27}'
	$(CHECK) -DFIVEDX_HAS_ACTUATORS=0 -DFIVEDX_INPUT_COUNT=2 -DFIVEDX_INPUT_ACTIVE_LOW=1
	$(CHECK) $(ALL_IN_ONE) -DFIVEDX_INPUT_COUNT=4 -DESP_ARDUINO_VERSION_MAJOR=3
	@# actuators: analog DACs with sensors and a supply input, valves, PWM with sensors on other I2C pins, 2 and 3 actuators
	$(CHECK) -DFIVEDX_OUTPUT_DAC=1 -DFIVEDX_FEEDBACK=1 -DFIVEDX_READY_PIN=39
	$(CHECK) -DFIVEDX_OUTPUT_DAC=1 -DFIVEDX_FEEDBACK=1 -DFIVEDX_READY_PIN=39 -DESP_ARDUINO_VERSION_MAJOR=3 -DFIVEDX_AXES=3
	$(CHECK) -DFIVEDX_OUTPUT_VALVES=1 -DFIVEDX_AXES=3 -DFIVEDX_READY_PIN=39
	$(CHECK) -DFIVEDX_OUTPUT_VALVES=1 -DFIVEDX_AXES=2 -DESP_ARDUINO_VERSION_MAJOR=3
	$(CHECK) -DFIVEDX_FEEDBACK=1 -DFIVEDX_I2C_SDA_PIN=5 -DFIVEDX_I2C_SCL_PIN=13
	$(CHECK) -DFIVEDX_AXES=2 -DFIVEDX_OUTPUT_DAC=1 -DFIVEDX_HAS_DMX=1
	@# RC servos (servo arms): USB serial and Wi-Fi, both Arduino cores, other pulses, on an Ethernet board, linear RC servos
	$(CHECK) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=0 -DFIVEDX_RC_SERVO=1
	$(CHECK) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=1 -DFIVEDX_RC_SERVO=1 -DESP_ARDUINO_VERSION_MAJOR=3
	$(CHECK) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=0 -DFIVEDX_RC_SERVO=1 -DFIVEDX_SERVO_MIN_US=1000 -DFIVEDX_SERVO_MAX_US=2000 -DFIVEDX_SERVO_TRAVEL_DEG=120
	$(CHECK) -DFIVEDX_RC_SERVO=1
	$(CHECK) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=0 -DFIVEDX_RC_SERVO=1 -DFIVEDX_ROTARY=0 -DFIVEDX_AXES=3
	@# a pin used twice must stop the build: the default I2S pins belong to the platform outputs
	@if $(CHECK) -DFIVEDX_HAS_AUDIO=1 2>/dev/null; then echo "pin conflict was NOT detected"; exit 1; fi
	@if $(CHECK) -DFIVEDX_HAS_DMX=1 -DFIVEDX_DMX_TX_PIN=14 2>/dev/null; then echo "pin conflict was NOT detected"; exit 1; fi
	@if $(CHECK) -DFIVEDX_INPUT_COUNT=9 2>/dev/null; then echo "too many seat buttons were NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_INPUT_COUNT=5 2>/dev/null; then echo "a missing input pin was NOT detected"; exit 1; fi
	@if $(CHECK) -DFIVEDX_INPUT_COUNT=1 -DFIVEDX_INPUT_PINS='{14}' 2>/dev/null; then echo "a button on a platform output was NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_INPUT_COUNT=1 -DFIVEDX_INPUT_PINS='{21}' 2>/dev/null; then echo "a button on an Ethernet pin was NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_INPUT_COUNT=2 -DFIVEDX_INPUT_PINS='{13,13}' 2>/dev/null; then echo "a pin with two buttons was NOT refused"; exit 1; fi
	@if $(CHECK) $(FX_ONLY) -DFIVEDX_INPUT_COUNT=1 -DFIVEDX_INPUT_PINS='{17}' 2>/dev/null; then echo "a button on the DMX pin was NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_OUTPUT_DAC=1 -DFIVEDX_OUTPUT_VALVES=1 2>/dev/null; then echo "two output kinds were NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_AXES=7 2>/dev/null; then echo "seven actuators were NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_FEEDBACK=1 2>/dev/null; then echo "I2C on the PWM output pins was NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_OUTPUT_DAC=1 -DFIVEDX_READY_PIN=14 2>/dev/null; then echo "the ready input on an I2C pin was NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_OUTPUT_DAC=1 -DFIVEDX_I2C_SDA_PIN=21 2>/dev/null; then echo "I2C on an Ethernet pin was NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_OUTPUT_VALVES=1 -DFIVEDX_INPUT_COUNT=1 -DFIVEDX_INPUT_PINS='{2}' 2>/dev/null; then echo "a button on a valve output was NOT refused"; exit 1; fi
	@if $(CHECK) -DFIVEDX_NET_ETHERNET=0 -DFIVEDX_NET_WIFI=0 -DFIVEDX_RC_SERVO=1 -DFIVEDX_INPUT_COUNT=1 -DFIVEDX_INPUT_PINS='{21}' 2>/dev/null; then echo "a button on a servo output was NOT refused"; exit 1; fi
	@echo "main.cpp compile check OK (Arduino-ESP32 2.x and 3.x APIs; Ethernet, Wi-Fi and serial; platform, effects-only and all-in-one builds; seat buttons; PWM, analog DAC and valve outputs, RC servos, sensors, supply input, 2-6 actuators; pin conflicts refused)"

ARDUINO_CHECK := $(CXX) -std=gnu++11 -Wall -Wextra -Werror -pedantic -fsyntax-only $(ARDUINO) -x c++ $(FW)/src/main_arduino.cpp
LINEAR := -DFIVEDX_ROTARY=0 '-DFIVEDX_STROKE_UM={100000,100000,100000,100000,100000,100000}' '-DFIVEDX_PARK_UM={50000,50000,50000,50000,50000,50000}'

# The build variants of the Arduino firmware, against the stand-ins of arduino_host/ (not the Arduino core).
check-arduino:
	$(ARDUINO_CHECK)
	$(ARDUINO_CHECK) -DFIVEDX_PLATFORM_ID=2 -DFIVEDX_AXES=3 '-DFIVEDX_SERVO_PINS={9,10,11}'
	$(ARDUINO_CHECK) -DFIVEDX_SERVO_MIN_US=1000 -DFIVEDX_SERVO_MAX_US=2000 -DFIVEDX_SERVO_TRAVEL_DEG=120
	$(ARDUINO_CHECK) -DFIVEDX_ESTOP_PIN=8 -DFIVEDX_STATUS_LED_PIN=-1
	$(ARDUINO_CHECK) -DUSBCON=1 '-DFIVEDX_SERVO_PINS={0,1,2,3,4,5}'
	$(ARDUINO_CHECK) $(LINEAR)
	$(ARDUINO_CHECK) -DFIVEDX_PCA9685=1
	$(ARDUINO_CHECK) -DFIVEDX_PCA9685=1 -DFIVEDX_AXES=3 '-DFIVEDX_PCA9685_CHANNELS={8,9,10}' -DFIVEDX_PCA9685_ADDRESS=0x41 -DFIVEDX_PCA9685_OSC_HZ=27000000UL
	@# what must stop the build
	@if $(ARDUINO_CHECK) -DFIVEDX_AXES=7 2>/dev/null; then echo "seven servos were NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) '-DFIVEDX_SERVO_PINS={2,3,4,5,6,2}' 2>/dev/null; then echo "a pin with two servos was NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) '-DFIVEDX_SERVO_PINS={0,3,4,5,6,7}' 2>/dev/null; then echo "a servo on the USB link's pin was NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) '-DFIVEDX_SERVO_PINS={8,9,10,11,12,13}' 2>/dev/null; then echo "a servo on the LED's pin was NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) -DFIVEDX_ESTOP_PIN=4 2>/dev/null; then echo "the e-stop input on a servo's pin was NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) -DFIVEDX_ESTOP_PIN=13 2>/dev/null; then echo "the e-stop input on the LED's pin was NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) -DFIVEDX_SERVO_MIN_US=300 2>/dev/null; then echo "a pulse below 400 us was NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) -DFIVEDX_SERVO_MIN_US=2000 -DFIVEDX_SERVO_MAX_US=1000 2>/dev/null; then echo "exchanged pulses were NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) -DFIVEDX_ROTARY=0 2>/dev/null; then echo "linear servos without a stroke were NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) -DFIVEDX_PCA9685=1 '-DFIVEDX_PCA9685_CHANNELS={0,1,2,3,4,0}' 2>/dev/null; then echo "a shield channel with two servos was NOT refused"; exit 1; fi
	@if $(ARDUINO_CHECK) -DFIVEDX_PCA9685=1 '-DFIVEDX_PCA9685_CHANNELS={0,1,2,3,4,16}' 2>/dev/null; then echo "shield channel 16 was NOT refused"; exit 1; fi
	@echo "main_arduino.cpp compile check OK (C++11; 3 and 6 servos, other pulses, e-stop input, no LED, a board with USB in its chip, linear RC servos, a PCA9685 servo shield; wrong pins, channels and pulses refused)"

clean:
	rm -f test_link test_link_small test_fx test_io fxnode_sim arduino_sim arduino_main.o
