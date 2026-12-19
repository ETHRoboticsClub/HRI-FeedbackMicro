# Actuator board – hardware

![Schematic](schematics/feedback_system.svg)

Source: [`feedback_system.kicad_sch`](feedback_system.kicad_sch) (KiCad 9).
The PCA9685 board symbol lives in the project library [`feedback.kicad_sym`](feedback.kicad_sym).
Regenerate the SVG/PDF and run the electrical rules check with `make` in this folder.

## Architecture

The wiring needs only **male–male jumpers and a breadboard**, and **no external supply**: everything
runs from the Arduino's 5V, which comes from USB (see [Power](#power)).

- **Servos**: driven by the PCA9685 over I²C. Their 3-pin plugs go straight into the CH0 / CH1 triplets.
- **ERMs and DC motor**: driven directly from Arduino PWM/digital pins. The ULN2803A and the
  DFRobot DRI0044 motor driver sit on the breadboard, and jumpers go from the Arduino's female headers to the breadboard.

| Arduino pin | Goes to | Function |
|---|---|---|
| D3 | ULN2803A pin 1 (IN1) | ERM 1 intensity (PWM) |
| D5 | ULN2803A pin 2 (IN2) | ERM 2 intensity (PWM) |
| D6 | ULN2803A pin 3 (IN3) | ERM 3 intensity (PWM) |
| D9 | ULN2803A pin 4 (IN4) | ERM 4 intensity (PWM) |
| D10 | DRI0044 DIR1 | DC motor direction |
| D11 | DRI0044 PWM1 | DC motor speed (PWM) |
| SDA / SCL | PCA9685 SDA / SCL | servo commands (I²C) |
| A0 | FSR + 10k to GND | force sensor |

| PCA9685 channel | Goes to |
|---|---|
| CH0 | Servo 1 (plugged in directly) |
| CH1 | Servo 2 (plugged in directly) |
| CH2–CH15 | free |

## Wiring list

Every connection on the schematic, one wire per row. All GND symbols are the same common ground.

### Arduino UNO R4 Minima
| Pin | To |
|---|---|
| 5V | PCA9685 VCC, DRI0044 VCC, FSR pin 1 |
| GND | common GND (breadboard GND rail) |
| SDA / SCL | PCA9685 SDA / SCL |
| D3, D5, D6, D9 | ULN2803A pins 1, 2, 3, 4 |
| D10, D11 | DRI0044 DIR1, PWM1 |
| A0 | FSR pin 2 + 10k resistor to GND |

### PCA9685 breakout
The schematic draws the board as you see it: the control header (GND, OE, SCL, SDA, VCC, V+)
and 16 output triplets **PWM / V+ / GND** (yellow / red / black). On the board, every red V+ pin
is the V+ rail and every black pin is GND. The schematic shows this with a `+5V` label or a
GND symbol on each red or black pin that is in use.

| Pin | To |
|---|---|
| GND | common GND |
| OE | not connected (pulled low on the board → outputs enabled) |
| SCL / SDA | Arduino SCL / SDA |
| VCC | Arduino 5V (logic) |
| V+ screw terminal | Arduino 5V (servo power; see [Power](#power)) |
| CH0 triplet | Servo 1 plug (yellow, red, black) |
| CH1 triplet | Servo 2 plug |

If the header pins point down, the board can sit in the breadboard by that header.
**Never push the triplet pins into a breadboard**: the breadboard joins holes in groups of five,
which shorts PWM, V+ and GND together.

### ULN2803A (DIP-18, on the breadboard)
| Pin | To |
|---|---|
| 1–4 (IN1–IN4) | Arduino D3, D5, D6, D9 |
| 5–8 (IN5–IN8) | GND (unused inputs) |
| 9 (GND) | GND |
| 10 (COM) | 5V rail (needed for the flyback diodes) |
| 18, 17, 16, 15 (OUT1–OUT4) | ERM 1–4 negative lead |
| 11–14 (OUT8–OUT5) | not connected |

ERM 1–4 positive leads → 5V rail.

### DFRobot Fermion TB6612FNG 2x1.2A motor driver (DRI0044, on the breadboard)
[Wiki](https://wiki.dfrobot.com/2x1.2A_DC_Motor_Driver__TB6612FNG__SKU__DRI0044). The board has two
6-pin headers:

| Header | Pin | To |
|---|---|---|
| J2 (control) | 1 DIR1 | Arduino D10 |
| | 2 PWM1 | Arduino D11 |
| | 3 PWM2 | GND (motor B unused) |
| | 4 DIR2 | GND (feeds a CMOS inverter, so it must not float) |
| | 5 GND | GND |
| | 6 VCC | Arduino 5V |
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

### Power
**Everything runs from the Arduino 5V pin, i.e. from USB-C.** There is no external supply.

How to wire it:
1. Run a jumper from the **Arduino 5V** to a **breadboard + rail**, and from the **Arduino GND** to a **breadboard − rail**.
2. From the + rail, run jumpers to:
   - PCA9685 **VCC** (header pin), and
   - the PCA9685 **V+ screw terminal** (screw a male jumper end into it).
   This is the jumper drawn between VCC and V+ on the schematic.
3. Run ULN2803A **pin 10 (COM)** and the four **ERM + leads** to the + rail.
4. **Never connect anything to VIN.**

**Current budget.** A laptop USB port gives about 0.5–0.9 A in total, and the whole system has to fit in that:

| Load | Typical current |
|---|---|
| Arduino + PCA9685 logic + FSR | ~50–80 mA |
| 4 ERMs (50 % cap) | ~150–250 mA |
| Micro servo, moving | ~150–300 mA each (~0.7 A if blocked) |

To stay inside it, the firmware:
- caps the ERM duty at **50 %**, and
- starts the two servos **600 ms apart**.

Keep the servo horns free to move, and test the servos and the ERMs separately before running both together.
A phone charger or power bank on the USB-C port usually gives more current than a laptop port.

**Signs of overload:** the Arduino resets, the serial port disconnects, or the servos twitch.
If you see these, unplug and reduce the load.

**Later, for a sturdier build:** add a separate 5 V ≥ 3 A supply on the PCA9685 V+ terminal plus a
1000 µF capacitor, and remove the VCC↔V+ jumper. Then the ERM cap can go back to 70 %.

**DC motor (not used for now):** VM needs its own supply (J2, 2.5–12 V). Never connect VM to the
Arduino 5V, since a motor's start-up current would reset the board.

## Notes

- **All grounds must be common**: Arduino, PCA9685, ULN2803A, DRI0044, and the motor supply if used.
- Powering the servos from the Arduino 5V is only acceptable for **micro servos with no load**. Larger servos need their own supply.
- PCA9685 breakout: the SDA/SCL pull-ups, the OE pull-down and the address jumpers (all open → **0x40**)
  are on the board, so none of them need wiring.
- The ERMs and the motor use the Arduino's own PWM (around 490 Hz), so the DC motor doesn't hum the way
  it would at the PCA9685's 50 Hz servo frequency.
- The ERMs are ~3 V parts. The ULN2803A drops ~1 V, so from 5 V they see ~4 V; the firmware caps duty at 50 % for USB power (70 % is fine with a separate supply).
- The DRI0044 handles 1.2 A continuous per channel (2 A continuous pulse, 3.2 A single pulse). Check this against the DC motor's stall current.
