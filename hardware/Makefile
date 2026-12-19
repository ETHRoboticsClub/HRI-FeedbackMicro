# Schematic outputs via kicad-cli (KiCad 8+).
#   make        -> svg + pdf into $(OUT), then ERC
#   make erc    -> electrical rules check; fails only on errors,
#                  warnings are listed in erc.rpt
SCH := feedback_system.kicad_sch
OUT := schematics

.PHONY: all erc svg pdf
all: svg pdf erc

$(OUT):
	mkdir -p $@

svg: | $(OUT)
	kicad-cli sch export svg --exclude-drawing-sheet -o $(OUT) $(SCH)

pdf: | $(OUT)
	kicad-cli sch export pdf -o $(OUT)/feedback_system.pdf $(SCH)

erc:
	kicad-cli sch erc --severity-error --exit-code-violations -o erc.rpt $(SCH) \
		|| { cat erc.rpt; exit 1; }
	@kicad-cli sch erc --severity-all -o erc.rpt $(SCH) >/dev/null; \
		grep -q "Warnings 0" erc.rpt || echo "ERC passed with warnings, see erc.rpt"
