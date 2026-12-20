// Pin map and tuning for the Seeed XIAO ESP32-C3. Wiring: hardware/README.md.
// Pins are GPIO numbers; the XIAO silkscreen name (D0..D10) is in the comment.
// 3.3 V logic: nothing may drive a pin above 3.3 V.
//
// Avoided on purpose: GPIO2 (D0), GPIO8 (D8), GPIO9 (D9) are strapping pins and must not be
// pulled low at reset, and the ULN2803A inputs and the FSR divider pull to GND. They only get
// loads that leave them high (motor driver inputs, UART RX).
#pragma once
#include <Arduino.h>

namespace cfg {

// ---- host link: frames arrive over USB (native USB-CDC), or a Bluetooth serial module
// (HC-05 / HC-06, 3.3 V logic) on Serial1. Stats always go out over USB.
constexpr bool     HOST_OVER_BLUETOOTH = false;
constexpr uint32_t BT_BAUD          = 115200;  // module must be set to the same rate (AT command)
constexpr int8_t   BT_RX_PIN        = 2;       // D0 <- module TXD (idles high: safe on a strapping pin)
constexpr int8_t   BT_TX_PIN        = 21;      // D6 -> module RXD (also prints the boot log)
constexpr uint32_t FRAME_TIMEOUT_MS = 250;     // no valid frame for this long -> ERMs off, servos hold

// ---- debug stats over USB, once per second (does nothing if USB is not connected)
constexpr bool     USB_STATS        = true;

// ---- servos on the PCA9685 breakout (I2C). Power its VCC from 3V3, not 5V: its SDA/SCL
// pull-ups go to VCC, and the ESP32-C3 pins are not 5 V tolerant.
constexpr uint8_t  I2C_SDA          = 6;  // D4
constexpr uint8_t  I2C_SCL          = 7;  // D5
constexpr uint8_t  PCA_ADDR         = 0x40;
constexpr uint32_t I2C_CLOCK_HZ     = 400000;
constexpr uint8_t  NUM_SERVOS       = 2;
constexpr uint8_t  SERVO_CH[NUM_SERVOS] = {0, 1};  // PCA9685 channels
constexpr float    SERVO_FREQ_HZ    = 50.0f;
constexpr uint32_t PCA_OSC_HZ       = 27000000;    // calibrate if servo positions are off
constexpr uint16_t SERVO_MIN_US     = 500;         // check your servo's datasheet
constexpr uint16_t SERVO_MAX_US     = 2500;
constexpr float    SERVO_HOME_DEG   = 90.0f;
constexpr uint16_t SERVO_STAGGER_MS = 600;         // pause between servo starts (USB power)

// ---- ERMs: PWM (LEDC, analogWrite) -> ULN2803A IN1..IN4. 3.3 V drive is enough for the ULN.
constexpr uint8_t NUM_ERMS          = 4;
constexpr uint8_t ERM_PIN[NUM_ERMS] = {4, 5, 10, 20};  // D2, D3, D10, D7
constexpr float   ERM_MAX_DUTY      = 0.50f;  // USB power; 0.70 with a separate 5 V supply

// ---- DC motor: DFRobot DRI0044 (TB6612FNG), motor 1 (not driven by the frames yet)
// Strapping pins: fine here, the driver inputs do not pull them low at reset.
constexpr uint8_t MOT_DIR = 8;  // D8 -> DIR1 (board inverts it for the second input)
constexpr uint8_t MOT_PWM = 9;  // D9 -> PWM1 (also the BOOT button: pressing it stops the motor)

// ---- force sensor: FSR from 3V3 to A1, 10k from A1 to GND (not read by the firmware yet).
// ADC1 only: A3 (GPIO5) is on ADC2, which is unreliable on the C3.
constexpr uint8_t FSR_PIN = 3;  // D1 / A1

// ---- encoding: pressure[i] -> ERM i, linear between the two limits (sim units)
constexpr float PRESSURE_MIN = 0.0f;   // at or below: no vibration
constexpr float PRESSURE_MAX = 15.0f;  // at or above: full vibration (newtons from the sim)

// ---- encoding: wrist angle[j] (degrees) -> servo j, linear and clamped
constexpr float WRIST_MIN_DEG = -90.0f;  // -> SERVO_MIN_DEG
constexpr float WRIST_MAX_DEG = 90.0f;   // -> SERVO_MAX_DEG
constexpr float SERVO_MIN_DEG = 0.0f;    // swap these two to reverse the direction
constexpr float SERVO_MAX_DEG = 180.0f;

}  // namespace cfg
