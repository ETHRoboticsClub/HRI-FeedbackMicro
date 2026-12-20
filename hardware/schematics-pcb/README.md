# BRI-FeedbackPCB

Battery-powered actuator board for the haptic feedback setup: a bare nRF54L15 drives 4 ERMs (fingertip
pressure) and 2 servos (wrist), receiving the same 30-byte frames as the breadboard version over
BLE (Nordic UART Service) or USB (CP2102N serial bridge).

Open `feedback_pcb.kicad_pro` in KiCad 10. Install **JLCPCB Tools / PCM_JLCPCB libraries** from the
Plugin and Content Manager first (the sheets embed copies, but footprints need the library).

## Block diagram

```
USB-C ──F1/D1/U2── VUSB ──┬─ BQ24074 charger (power path) ── VSYS ─┬─ SW1 → AP2112K-3.3 → +3V3 → nRF54L15, FSR
          D+/D-           │        │                               └─ ERM+ (4× AO3400A low-side, flyback diodes)
            └── CP2102N ──┘        └─ VBAT (1S LiPo, protected) ── Q20 P-FET (SERVO_EN) → TPS61022 boost → +5V → servos
                (UART, USB-powered only)       └─ 1M/1M divider → VBAT_SENSE
```

## Sheets

| Sheet | Contents |
|---|---|
| Power | USB-C (CC 5.1k), polyfuse, TVS, USBLC6 ESD, BQ24074 charger, JST-PH battery, VBAT divider, slide switch → LDO enable, servo load switch + 5 V boost, test points |
| MCU | nRF54L15-QFAA (QFN48) with crystals, DC/DC, antenna; CP2102N; TC2030 SWD; reset + user button; status LED; FSR input; 12-pin expansion header |
| ERM drivers | 4 × AO3400A, 100 Ω gate, 100k pull-down, B5819W flyback, 100 nF across the motor |
| Servos | 2 × 3-pin headers, 100 Ω series, 680 µF bulk + 10 µF per header on +5V |

`dc_motor.kicad_sch` is kept in the folder but not linked into the hierarchy (DC motor dropped; P1.02/P1.03 on the expansion header can drive a TB6612 board later).

## nRF54L15 pin map

| Function | Pin | Notes |
|---|---|---|
| ERM1–4 PWM | P1.06, P1.07, P1.08, P1.09 | PWM20, ~20 kHz |
| SERVO1/2 PWM | P1.10, P1.11 | PWM21, 50 Hz |
| SERVO_EN | P1.12 | high = servo rail on (100k pull-down → off at reset) |
| UART TX / RX | P1.13 / P1.14 | UARTE20 ↔ CP2102N RXD/TXD through 1k |
| VBAT_SENSE | P1.04 / AIN0 | VBAT / 2 |
| FSR | P1.05 / AIN1 | 3V3 → FSR → 10k to GND |
| PGOOD_N / CHG_N | P0.00 / P0.01 | open drain from BQ24074, 100k pull-ups |
| LED / button | P0.02 / P0.03 | button to GND, use internal pull-up |
| LFXO / HFXO | P1.00–P1.01 / XC1–XC2 | 32.768 kHz / 32 MHz |
| Expansion | P1.02, P1.03, P0.04, P2.00–P2.05 | P1.02/P1.03 are NFC pins: set to GPIO in UICR |
| SWD | SWDIO, SWDCLK, nRESET | Tag-Connect TC2030-NL |

PWM20/21 and UARTE20 can only use port P1 pins (peripheral power domain).

## Power budget (estimate)

| Load | Average | Peak |
|---|---|---|
| nRF54L15 BLE connected + logic | ~5 mA | ~10 mA |
| 4 ERMs (~70 mA each, ~25 % use) | ~70 mA | ~300 mA |
| 2 servos at 5 V via boost | ~190 mA | ~2.2 A |
| **Total from the cell** | **~270 mA** | **~2.5 A** |

8 h ≈ 2.2 Ah → 1S ~3000 mAh protected cell that can deliver ≥3 A. Charging at ~1 A takes ~3 h.

## To verify before layout

Values marked VERIFY in the schematic were not checked against a datasheet yet:

- nRF54L15 reference circuit (PS, QFN48, DC/DC on): L10, C56–C58 (DECD/DECA/DECRF), whether the internal crystal load capacitors are enough, antenna match C59/L11/C60 (tune with a VNA).
- BQ24074: R31 ISET (1 A), R32 ILIM, R33/R34 (TMR/ITERM DNP = defaults?), TS with fixed 10k.
- TPS61022: VREF for R39/R40 (5 V), L20 saturation current, current limit vs. servo stall.
- CP2102N: VBUS divider (R50/R51) and RST pull-up per AN/datasheet.
- ERMs run from VSYS (up to 4.4 V on USB): firmware caps the duty for 3 V motors.

## Firmware

The Arduino firmware in `src/` targets the breadboard (XIAO ESP32-C3). This board needs a Zephyr / nRF Connect SDK
port (`peripheral_uart` sample for NUS) with the same frame protocol, watchdog and mappings.
