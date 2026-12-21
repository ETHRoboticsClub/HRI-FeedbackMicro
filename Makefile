# Firmware build for the Seeed XIAO ESP32-C3 (wraps PlatformIO).
#   make            compile
#   make upload     compile and flash (board on USB-C; if it is not found, hold BOOT while plugging in)
#   make monitor    serial monitor (115200 baud, Ctrl+C to quit)
#   make flash      upload, then open the monitor
#   make servo-test flash the servo bench test (src/tests/servo_test.cpp) and open the monitor
#   make clean      remove build output
#   make hardware   regenerate schematic SVG/PDF and run ERC (hardware/Makefile)
#
# Feedback PCB layout helpers (hardware/schematics-pcb/scripts, settings in layout_config.py).
# Close the project in KiCad first: they edit the board file.
#   make pcb-setup  board outline, 4 layers, design rules, net classes, GND pours, antenna keep-out
#   make pcb-place  draft placement of all parts (keeps footprints you locked with L)
#   make pcb-check   DRC + schematic parity + layout rules; lists show-stoppers (read-only)
#   make pcb-gerbers export 4-layer Gerbers/drills zip + JLCPCB BOM & CPL CSVs (read-only)

# Use `pio` from PATH if available, otherwise the copy installed by the VS Code extension.
PIO ?= $(shell command -v pio 2>/dev/null || echo $(HOME)/.platformio/penv/bin/pio)
# Optional: make upload PORT=/dev/ttyACM0
PORT ?=
PORT_ARG := $(if $(PORT),--upload-port $(PORT))
MON_ARG  := $(if $(PORT),--port $(PORT))
# KiCad's bundled Python (has the pcbnew module) and CLI
KICAD_PY  ?= $(firstword $(wildcard /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/*/bin/python3) python3)
KICAD_CLI ?= $(shell command -v kicad-cli 2>/dev/null || echo /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli)
PCB_DIR   := hardware/schematics-pcb
PCB       := $(PCB_DIR)/feedback_pcb.kicad_pcb
SCH       := $(PCB_DIR)/feedback_pcb.kicad_sch
GERBER_DIR    := $(PCB_DIR)/gerbers
GERBER_ZIP    := $(PCB_DIR)/feedback_pcb_gerbers.zip
BOM_CSV       := $(PCB_DIR)/feedback_pcb_bom.csv
CPL_CSV       := $(PCB_DIR)/feedback_pcb_cpl.csv
GERBER_LAYERS := F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts

.PHONY: all build upload monitor flash servo-test clean hardware pcb-setup pcb-place pcb-check pcb-gerbers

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

pcb-setup:
	$(KICAD_PY) $(PCB_DIR)/scripts/board_setup.py $(abspath $(PCB))

pcb-place:
	$(KICAD_PY) $(PCB_DIR)/scripts/place_draft.py $(abspath $(PCB))

pcb-check:
	$(KICAD_PY) $(PCB_DIR)/scripts/check_layout.py $(abspath $(PCB))

pcb-gerbers:
	rm -rf $(GERBER_DIR) $(GERBER_ZIP) $(BOM_CSV) $(CPL_CSV)
	mkdir -p $(GERBER_DIR)
	$(KICAD_CLI) pcb export gerbers \
		-o $(GERBER_DIR)/ \
		-l $(GERBER_LAYERS) \
		--exclude-value \
		--subtract-soldermask \
		--check-zones \
		$(PCB)
	$(KICAD_CLI) pcb export drill \
		-o $(GERBER_DIR)/ \
		--format excellon \
		--drill-origin absolute \
		--excellon-units mm \
		--excellon-zeros-format decimal \
		--excellon-separate-th \
		--generate-map \
		--map-format gerberx2 \
		$(PCB)
	cd $(GERBER_DIR) && zip -q -r ../$(notdir $(GERBER_ZIP)) .
	$(KICAD_CLI) sch export bom \
		--fields "Value,Reference,Footprint,LCSC" \
		--labels "Comment,Designator,Footprint,LCSC Part #" \
		--group-by "Value,Footprint,LCSC" \
		--exclude-dnp \
		--ref-range-delimiter "" \
		-o $(BOM_CSV) \
		$(SCH)
	$(KICAD_CLI) pcb export pos \
		--format csv \
		--units mm \
		--side both \
		--exclude-dnp \
		-o $(GERBER_DIR)/_raw_pos.csv \
		$(PCB)
	python3 -c 'import csv; r=csv.DictReader(open("$(GERBER_DIR)/_raw_pos.csv")); w=csv.writer(open("$(CPL_CSV)","w",newline="")); w.writerow(["Designator","Mid X","Mid Y","Layer","Rotation"]); [w.writerow([x["Ref"], "{:.4f}mm".format(float(x["PosX"])), "{:.4f}mm".format(float(x["PosY"])), x["Side"].capitalize(), "{:.2f}".format(float(x["Rot"])%360)]) for x in r]'
	rm -f $(GERBER_DIR)/_raw_pos.csv
	@echo "JLCPCB files ready:"
	@echo "  Gerbers: $(GERBER_ZIP)"
	@echo "  BOM:     $(BOM_CSV)"
	@echo "  CPL:     $(CPL_CSV)"
