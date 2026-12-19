# Firmware build for the Arduino UNO R4 Minima (wraps PlatformIO).
#   make            compile
#   make upload     compile and flash (board on USB-C)
#   make monitor    serial monitor (9600 baud, Ctrl+C to quit)
#   make flash      upload, then open the monitor
#   make clean      remove build output
#   make hardware   regenerate schematic SVG/PDF and run ERC (hardware/Makefile)

# Use `pio` from PATH if available, otherwise the copy installed by the VS Code extension.
PIO ?= $(shell command -v pio 2>/dev/null || echo $(HOME)/.platformio/penv/bin/pio)
# Optional: make upload PORT=/dev/ttyACM0
PORT ?=
PORT_ARG := $(if $(PORT),--upload-port $(PORT))
MON_ARG  := $(if $(PORT),--port $(PORT))

.PHONY: all build upload monitor flash clean hardware

all: build

build:
	$(PIO) run

upload:
	$(PIO) run -t upload $(PORT_ARG)

monitor:
	$(PIO) device monitor $(MON_ARG)

flash: upload monitor

clean:
	$(PIO) run -t clean

hardware:
	$(MAKE) -C hardware all
