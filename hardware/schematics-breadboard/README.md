# Actuator board – hardware (Seeed XIAO ESP32-C3)

> **The schematic below still shows the Arduino UNO R4 Minima version** (that version lives on
> `main`). The tables in this README are the XIAO ESP32-C3 wiring and match `src/config.h`.

![Schematic](schematics/feedback_system.svg)

Source: [`feedback_system.kicad_sch`](feedback_system.kicad_sch) (KiCad 9).
The PCA9685 board symbol lives in the project library [`feedback.kicad_sym`](feedback.kicad_sym).
Regenerate the SVG/PDF and run the electrical rules check with `make` in this folder.

## Architecture

The wiring needs only **male–male jumpers and a breadboard**, and **no external supply**: everything
runs from the XIAO's 5V pin, which is USB power (see [Power](#power)).

- **Servos**: driven by the PCA9685 over I²C. Their 3-pin plugs go straight into the CH0 / CH1 triplets.
- **ERMs and DC motor**: driven directly from XIAO PWM/digital pins. The ULN2803A and the
  DFRobot DRI0044 motor driver sit on the breadboard.

**The XIAO is a 3.3 V part and its pins are not 5 V tolerant.** Every module whose pins connect to it
(PCA9685, DRI0044, FSR) gets its logic supply from **3V3**. Only loads (ERMs, servo power) use 5V.

| XIAO pin | GPIO | Goes to | Function |
|---|---|---|---|
| D2 | 4 | ULN2803A pin 1 (IN1) | ERM 1 intensity (PWM) |
| D3 | 5 | ULN2803A pin 2 (IN2) | ERM 2 intensity (PWM) |
| D7 | 20 | ULN2803A pin 3 (IN3) | ERM 3 intensity (PWM) |
| D10 | 10 | ULN2803A pin 4 (IN4) | ERM 4 intensity (PWM) |
| D8 | 8 | DRI0044 DIR1 | DC motor direction |
| D9 | 9 | DRI0044 PWM1 | DC motor speed (PWM) |
| D4 (SDA) | 6 | PCA9685 SDA | servo commands (I²C) |
| D5 (SCL) | 7 | PCA9685 SCL | servo commands (I²C) |
| D1 (A1) | 3 | FSR + 10k to GND | force sensor |
| D0, D6 | 2, 21 | free | (D0 is a strapping pin, D6 prints the boot log) |

| PCA9685 channel | Goes to |
|---|---|
| CH0 | Servo 1 (plugged in directly) |
| CH1 | Servo 2 (plugged in directly) |
| CH2–CH15 | free |

### Why these pins
- **D0 (GPIO2), D8 (GPIO8) and D9 (GPIO9) are strapping pins**: the chip reads them at reset to pick
  its boot mode, and they must not be pulled low then. The ULN2803A inputs and the FSR divider pull to
  GND, so they are kept off these pins. The DRI0044 inputs and a UART RX line leave them high, so they
  are fine there. D9 is also the BOOT button: pressing it while running only stops the motor.
- **The FSR is on A1**, which is on ADC1. A3 (D3) is on ADC2, which is unreliable on the ESP32-C3, so it drives an ERM instead.
- **D6 (TX) prints the ROM boot log at reset**, so it does not drive an ERM.
- The host link is native USB or the chip's built-in Bluetooth LE, so no UART pins are needed.

## Wiring list

All GND connections are the same common ground.

### Seeed XIAO ESP32-C3
| Pin | To |
|---|---|
| 5V | breadboard 5V rail: PCA9685 V+, ULN2803A COM, ERM + leads |
| 3V3 | breadboard 3V3 rail: PCA9685 VCC, DRI0044 VCC, FSR pin 1 |
| GND | common GND (breadboard GND rail) |
| D4 / D5 | PCA9685 SDA / SCL |
| D2, D3, D7, D10 | ULN2803A pins 1, 2, 3, 4 |
| D8, D9 | DRI0044 DIR1, PWM1 |
| D1 | FSR pin 2 + 10k resistor to GND |

### PCA9685 breakout
The board has a control header (GND, OE, SCL, SDA, VCC, V+) and 16 output triplets
**PWM / V+ / GND** (yellow / red / black). Every red V+ pin is the V+ rail, every black pin is GND.

| Pin | To |
|---|---|
| GND | common GND |
| OE | not connected (pulled low on the board → outputs enabled) |
| SCL / SDA | XIAO D5 / D4 |
| VCC | **3V3** (logic; its I²C pull-ups go to VCC, so 5V here would put 5V on the XIAO pins) |
| V+ screw terminal | **5V** rail (servo power) |
| CH0 triplet | Servo 1 plug (yellow, red, black) |
| CH1 triplet | Servo 2 plug |

With VCC at 3.3 V the servo signal is 3.3 V, which hobby servos accept.
**Never push the triplet pins into a breadboard**: the breadboard joins holes in groups of five,
which shorts PWM, V+ and GND together.

### ULN2803A (DIP-18, on the breadboard)
| Pin | To |
|---|---|
| 1–4 (IN1–IN4) | XIAO D2, D3, D7, D10 |
| 5–8 (IN5–IN8) | GND (unused inputs) |
| 9 (GND) | GND |
| 10 (COM) | 5V rail (needed for the flyback diodes) |
| 18, 17, 16, 15 (OUT1–OUT4) | ERM 1–4 negative lead |
| 11–14 (OUT8–OUT5) | not connected |

ERM 1–4 positive leads → 5V rail. A 3.3 V input drives the ULN2803A fully (its inputs have 2.7k series resistors).

### DFRobot Fermion TB6612FNG 2x1.2A motor driver (DRI0044, on the breadboard)
[Wiki](https://wiki.dfrobot.com/2x1.2A_DC_Motor_Driver__TB6612FNG__SKU__DRI0044). The board has two
6-pin headers:

| Header | Pin | To |
|---|---|---|
| J2 (control) | 1 DIR1 | XIAO D8 |
| | 2 PWM1 | XIAO D9 |
| | 3 PWM2 | GND (motor B unused) |
| | 4 DIR2 | GND (feeds a CMOS inverter, so it must not float) |
| | 5 GND | GND |
| | 6 VCC | **3V3** (logic; TB6612 runs from 2.7–5.5 V) |
| J1 (motor) | 1 M1+ | DC motor |
| | 2 M1− | DC motor |
| | 3 M2+, 4 M2− | not connected |
| | 5 MGND | GND |
| | 6 VM | VMOT supply (2.5–12 V), see below |

How the board differs from a bare TB6612 (from DFRobot's schematic V1.0):
- **One direction pin per motor.** An on-board SN74LVC2G14 inverter makes AIN2 = DIR1 and AIN1 = NOT DIR1.
  As a result, PWM = 0 always means **short brake**; there is no coast mode.
- **STBY is tied to VCC on the board**, so the driver is always enabled.
- **It already has 22 µF + 100 nF on VM** and 100 nF on VCC, plus a power LED. MGND is joined to GND on the board.
- If "forward" spins the wrong way, swap the M1+ / M1− wires, or flip the sign in `setMotor()`.

## Host link: USB or Bluetooth LE

The firmware listens on both at once; the host uses whichever it likes. The frames are identical
(30 bytes, see `src/frame_reader.h`).

- **USB**: the XIAO's USB-C serial port, any baud rate. The once-per-second stats line goes out on
  the same port, so a USB host has to skip those text lines.
- **Bluetooth LE**: built into the ESP32-C3, no extra hardware. The board advertises as
  **`HRI-Feedback`** with the Nordic UART Service; the host writes frame bytes to the RX
  characteristic `6E400002-B5A3-F393-E0A9-E50E24DCCA9E` (write without response). Frames may be split
  across writes or packed several per write. Test it with `python3 tools/ble_send.py` (`pip install bleak`).
  With BLE the USB port is free, so `make monitor` shows the stats while the simulation runs.
  Range is a few metres, and the antenna connector must have the supplied antenna attached.

### Power
**Everything runs from USB-C.** The XIAO's **5V** pin is the USB 5 V; its **3V3** pin comes from the
on-board regulator. There is no external supply.

1. Jumper **XIAO 5V** → breadboard 5V rail, **XIAO 3V3** → a separate 3V3 rail, **XIAO GND** → GND rail.
   Keep the two supply rails apart and label them: mixing them up puts 5V on the XIAO's pins.
2. From the 5V rail: the PCA9685 **V+ screw terminal**, ULN2803A **pin 10 (COM)**, the four **ERM + leads**.
3. From the 3V3 rail: PCA9685 **VCC**, DRI0044 **VCC**, FSR pin 1.

**Current budget.** A laptop USB port gives about 0.5–0.9 A in total:

| Load | Typical current |
|---|---|
| XIAO (USB on, no Wi-Fi/BLE) + PCA9685 logic + FSR | ~30–60 mA |
| 4 ERMs (50 % cap) | ~150–250 mA |
| Micro servo, moving | ~150–300 mA each (~0.7 A if blocked) |

To stay inside it, the firmware caps the ERM duty at **50 %** and starts the two servos **600 ms apart**.
Keep the servo horns free to move, and test the servos and the ERMs separately before running both together.

**Signs of overload:** the XIAO resets, the serial port disconnects, or the servos twitch.

**Later, for a sturdier build:** add a separate 5 V ≥ 3 A supply on the PCA9685 V+ terminal plus a
1000 µF capacitor (common GND). Then the ERM cap can go back to 70 %.

**DC motor (not used for now):** VM needs its own supply (J2, 2.5–12 V). Never connect VM to the
XIAO 5V, since a motor's start-up current would reset the board.

## Notes

- **All grounds must be common**: XIAO, PCA9685, ULN2803A, DRI0044, and the motor supply if used.
- Powering the servos from USB 5V is only acceptable for **micro servos with no load**. Larger servos need their own supply.
- PCA9685 breakout: the SDA/SCL pull-ups, the OE pull-down and the address jumpers (all open → **0x40**)
  are on the board, so none of them need wiring.
- The ERMs and the motor use the ESP32's LEDC PWM (`analogWrite`, about 1 kHz).
- The ERMs are ~3 V parts. The ULN2803A drops ~1 V, so from 5 V they see ~4 V; the firmware caps duty at 50 % for USB power.
- The FSR is fed from 3V3. The ESP32-C3 ADC reads up to about 2.5 V at full attenuation, so hard presses
  saturate; use a smaller pull-down (e.g. 4.7k) if more range is needed at the top.
- **Flashing:** if `make upload` cannot find the board, hold **BOOT**, plug in USB-C (or press RESET), release BOOT, and upload again.
