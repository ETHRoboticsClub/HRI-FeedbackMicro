# Firmware build for the Seeed XIAO ESP32-C3 (wraps PlatformIO).
#   make            compile
#   make upload     compile and flash (board on USB-C; if it is not found, hold BOOT while plugging in)
#   make monitor    serial monitor (115200 baud, Ctrl+C to quit)
#   make flash      upload, then open the monitor
#   make servo-test flash the servo bench test (src/tests/servo_test.cpp) and open the monitor
#   make clean      remove build output
#   make hardware   regenerate schematic SVG/PDF and run ERC (hardware/Makefile)

# Use `pio` from PATH if available, otherwise the copy installed by the VS Code extension.
PIO ?= $(shell command -v pio 2>/dev/null || echo $(HOME)/.platformio/penv/bin/pio)
# Optional: make upload PORT=/dev/ttyACM0
PORT ?=
PORT_ARG := $(if $(PORT),--upload-port $(PORT))
MON_ARG  := $(if $(PORT),--port $(PORT))

.PHONY: all build upload monitor flash servo-test clean hardware

all: build

build:
	$(PIO) run

upload:
	$(PIO) run -t upload $(PORT_ARG)

monitor:
	$(PIO) device monitor $(MON_ARG)

flash: upload monitor

servo-test:
	$(PIO) run -e servo_test -t upload $(PORT_ARG)
	$(PIO) device monitor -e servo_test $(MON_ARG)

clean:
	$(PIO) run -t clean

hardware:
	$(MAKE) -C hardware all
