# BRI-FeedbackPCB

Battery-powered actuator board for the haptic feedback setup: a u-blox BMD-340 module (nRF52840,
pre-certified FCC/ISED/RED/MIC/RCM, PCB antenna) drives 4 ERMs (fingertip pressure) and 2 servos (wrist),
receiving the same 30-byte frames as the breadboard version over BLE (Nordic UART Service) or USB
(the nRF52840's own USB, CDC serial). Board 60 × 40 mm, 4 layers, all parts JLCPCB-assembled.

Open `feedback_pcb.kicad_pro` in KiCad 10. Install **JLCPCB Tools / PCM_JLCPCB libraries** from the
Plugin and Content Manager first (the sheets embed copies, but footprints need the library).

## Block diagram

```
USB-C ──F1/D1/U2── VUSB ──┬─ BQ24074 charger (power path) ── VSYS ─┬─ SW1 → AP2112K-3.3 → +3V3 → BMD-340, FSR
          D+/D-           │        │                               └─ ERM+ (4× AO3400A low-side, flyback diodes)
            └── BMD-340 USB (D+/D-, VBUS) └─ VBAT (1S LiPo, protected) ── Q20 P-FET (SERVO_EN) → TPS61022 boost → +5V → servos
                                               └─ 1M/1M divider → VBAT_SENSE
```

## Sheets

| Sheet | Contents |
|---|---|
| Power | USB-C (CC 5.1k), 1.5 A polyfuse (1206), SMF6.0A TVS, USBLC6 ESD, BQ24074 charger, JST-PH vertical battery, VBAT divider, MSK12C02 SMD slide switch → LDO enable, servo load switch + 5 V boost, test points |
| MCU | u-blox BMD-340-A-R (C5456944); TC2030 SWD; reset + user button (TS-1088); status LED; FSR input (JST-SH); 2×6 1.27 mm expansion header |
| ERM drivers | 4 × AO3400A, 100 Ω gate, 100k pull-down, B5819W flyback, 100 nF across the motor, JST-SH connectors |
| Servos | 2 × 3-pin headers, 100 Ω series, 470 µF polymer bulk + 10 µF per header on +5V |

Passives are 0402 (JLCPCB basic parts) except the ≥ 10 µF ceramics (0603/0805, DC-bias derating).

`dc_motor.kicad_sch` is kept in the folder but not linked into the hierarchy (DC motor dropped; P1.02/P1.03 on the expansion header can drive a TB6612 board later).

## BMD-340 pin map

| Function | Pin (module pad) | Notes |
|---|---|---|
| ERM1–4 PWM | P0.13–P0.16 (31–34) | PWM0, ~20 kHz (full-speed pins) |
| SERVO1/2 PWM | P0.17 (35), P0.21 (36) | PWM1, 50 Hz |
| SERVO_EN / LED | P0.20 (38) / P0.19 (37) | SERVO_EN high = servo rail on (100k pull-down → off at reset) |
| VBAT_SENSE / FSR | P0.02/AIN0 (15) / P0.03/AIN1 (19) | VBAT / 2; 3V3 → FSR → 10k to GND |
| BTN / PGOOD_N / CHG_N | P1.12–P1.14 (61–63) | button to GND (internal pull-up); BQ24074 open drain, 100k pull-ups |
| Reset | P0.18 (39) | set PSELRESET[0/1] = 0x7FFFFFD2 in UICR (Nordic examples do this) |
| USB | D+/D− (68/67), VBUS (66) | native USB CDC; VBUS = VUSB powers only the USB PHY |
| Expansion | P0.04/AIN2, P0.05/AIN3, P0.06, P0.07, P0.08, P0.11, P0.12, P1.09 | full-speed pins: any UART/I2C/SPI |
| SWD | SWDIO (44), SWCLK (43), P0.18 | Tag-Connect TC2030-NL |

Power: normal (LV) mode, VCC (17) and VCCH (65) both on +3V3. The 32 MHz crystal is in the module; the
32 kHz clock comes from the internal RC oscillator (P0.00/P0.01 left free). Pins P0.02/03, P0.09/10 (NFC),
P0.28–31, P1.01–07, P1.10–15 are "standard drive, < 10 kHz only": no PWM/UART there.

## Power budget (estimate)

| Load | Average | Peak |
|---|---|---|
| BMD-340 BLE connected + logic | ~5 mA | ~15 mA |
| 4 ERMs (~70 mA each, ~25 % use) | ~70 mA | ~300 mA |
| 2 servos at 5 V via boost | ~190 mA | ~2.2 A |
| **Total from the cell** | **~270 mA** | **~2.5 A** |

8 h ≈ 2.2 Ah → 1S ~3000 mAh protected cell that can deliver ≥3 A. Charging at ~1 A takes ~3 h.

## Checked against the datasheets

- BQ24074 (TI SLUS810N): R31 887 Ω → charge 1.00 A (K_ISET 890 AΩ, spread 0.90–1.10 A); R32 1.13 kΩ → input
  limit 1.43 A (K_ILIM 1610 AΩ, 1.33–1.52 A) with EN2 = IN, EN1 = GND; TMR and ITERM open = default timers and
  10 % termination; fixed 10 kΩ on TS is the datasheet's no-thermistor setup. Caps 10 µF on IN/OUT/BAT are in range.
  Note: F1 (1.5 A hold) is close to the 1.43 A input limit and derates when warm.
- Assembly parts: U5 BQ24074RGTR C54313, U7 TPS61022RWUR C915088, L20 Coilcraft XAL4020-102MEB C19276045.
- TPS61022 (TI SLVSDX7D): VREF 0.6 V → R39/R40 give 4.99 V (4.87–5.12 V); R40 < 300 kΩ as recommended.
  L20 1 µH (0.33–2.9 µH allowed); worst case peak ≈ 4.7 A (both servos stalled, 3.0 V cell) < 7 A Isat.
  Output > 40 µF (C11 bulk), so C37 100 pF C0G feed-forward across R39 (TI: zero at 2 kHz, 1/(2π·2 kHz·732 kΩ) ≈ 110 pF).

Still to verify:

- SW1 (MSK12C02): pad 2 assumed to be the common contact (KiCad footprint convention): beep it on the first board.
- ERMs run from VSYS (up to 4.4 V on USB): firmware caps the duty for 3 V motors.

## Layout workflow

Scripts in `scripts/` (settings in `scripts/layout_config.py`), run from the repo root with the project
**closed** in KiCad:

1. In KiCad: **Tools → Update PCB from Schematic (F8)** so every part is on the board, save, close.
2. `make pcb-setup`: 60 × 40 mm outline, 4 copper layers, JLCPCB-safe design rules, net classes
   (HighCurrent 1.0 mm, Power 0.5 mm, Supply, USB), GND pours on F.Cu/In1.Cu/B.Cu, antenna keep-out.
   Also writes the custom rules in `feedback_pcb.kicad_dru` (solid GND connection for IC/connector pins, the USB-C
   footprint's peg holes) and accepts one thermal spoke on small GND pads.
   Re-runnable; edit W/H in `layout_config.py` and run again to resize.
3. `make pcb-place`: draft placement. Connectors on the edges (USB-C, slide switch and JST-SH plugs facing
   out), BMD-340 on the top edge with the antenna end out, decoupling parts next to their pins, ERM drivers
   under their connectors, boost + bulk cap next to the servo headers. **It moves every footprint that
   isn't locked**: lock the ones you placed by hand (select, `L`) before re-running.
4. Refine the placement by hand in KiCad. Then route by hand, on the top layer where possible:
   the USB pair (key `6`), the module's VCC decoupling, the boost hot loop, and the power
   nets (VBAT, VBUS/VUSB, VSYS, VBOOST_IN/BOOST_SW, +5V, ERM−): short and at net-class width.
   Lock those tracks (`L`), save, close KiCad.
5. `autoroute.py` routes the remaining signal nets with Freerouting (headless, analytics off; downloaded once
   into `~/Library/Caches/freerouting`). It skips the net classes in `AUTOROUTE_SKIP` (power, USB, RF; route
   them too with `--skip RF,USB`), never narrows a track below its net-class width, and locks and keeps every
   track already on the board (`--rip-thin` first removes tracks narrower than their class). ~5 min for the
   default 10 passes; a copy of the board before
   routing goes to `feedback_pcb-backups/`. GND needs no tracks: vias to the GND pours/plane.
   Expect a few connections it can't finish: route those by hand.
6. Fill zones (`B`), save, close. `scripts/tidy_silk.py` then shrinks the reference labels to 0.8 mm (JLCPCB's
   minimum) and moves each to a free spot next to its part; labels with no free spot (small passives in dense areas)
   are hidden on the silkscreen but still found with KiCad's Find (`Ctrl+F`). Re-run it after moving parts.
7. `make pcb-check`: KiCad DRC + schematic parity + this design's rules. Exit code 1 while there are
   show-stoppers. It checks:
   - parts missing/extra vs. the schematic, overlaps, shorts, clearances, outline
   - every symbol pin has a pad (wrong footprint or pin numbering)
   - parts outside the board, connectors on an edge, USB-C/battery plug facing out
   - module antenna on the edge, keep-out present, no copper/parts/tracks in it, metal parts ≥ 5 mm away
   - distance of decoupling caps, boost hot loop, flyback diodes to their pins
   - after routing: track widths per net class, USB D+/D- length match, thermal vias under the charger pad (2×2, 0.3 mm drill)
   - tall parts (enclosure), DNP list, covered test points

Things the scripts can't judge: slide-switch actuator direction, the enclosure near the antenna (no metal
above/below it, no potting or coating: datasheet sec. 6.2), the charger exposed-pad paste pattern.

## Firmware

The Arduino firmware in `src/` targets the breadboard (XIAO ESP32-C3). This board needs a Zephyr / nRF Connect SDK
port (`peripheral_uart` sample for NUS) with the same frame protocol, watchdog and mappings.
