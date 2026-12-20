// Pin map and tuning. Keep in sync with hardware/feedback_system.kicad_sch.
#pragma once
#include <Arduino.h>

namespace cfg {

// ---- host link: frames arrive over USB, or a Bluetooth serial module (HC-05 / HC-06)
// on Serial1 (D0 = RX, D1 = TX). Stats always go out over USB.
constexpr bool     HOST_OVER_BLUETOOTH = false;
constexpr uint32_t BT_BAUD          = 115200;  // module must be set to the same rate (AT command)
constexpr uint32_t FRAME_TIMEOUT_MS = 250;     // no valid frame for this long -> ERMs off, servos hold

// ---- debug stats over USB, once per second (does nothing if USB is not connected)
constexpr bool     USB_STATS        = true;

// ---- servos on the PCA9685 breakout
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

// ---- ERMs: Arduino PWM -> ULN2803A IN1..IN4
constexpr uint8_t NUM_ERMS          = 4;
constexpr uint8_t ERM_PIN[NUM_ERMS] = {3, 5, 6, 9};
constexpr float   ERM_MAX_DUTY      = 0.50f;  // USB power; 0.70 with a separate 5 V supply

// ---- DC motor: DFRobot DRI0044 (TB6612FNG), motor 1 (not driven by the frames yet)
constexpr uint8_t MOT_DIR = 10;  // DIR1 (board inverts it for the second input)
constexpr uint8_t MOT_PWM = 11;  // PWM1

// ---- encoding: pressure[i] -> ERM i, linear between the two limits (sim units)
constexpr float PRESSURE_MIN = 0.0f;   // at or below: no vibration
constexpr float PRESSURE_MAX = 15.0f;  // at or above: full vibration (newtons from the sim)

// ---- encoding: wrist angle[j] (degrees) -> servo j, linear and clamped
constexpr float WRIST_MIN_DEG = -90.0f;  // -> SERVO_MIN_DEG
constexpr float WRIST_MAX_DEG = 90.0f;   // -> SERVO_MAX_DEG
constexpr float SERVO_MIN_DEG = 0.0f;    // swap these two to reverse the direction
constexpr float SERVO_MAX_DEG = 180.0f;

}  // namespace cfg
