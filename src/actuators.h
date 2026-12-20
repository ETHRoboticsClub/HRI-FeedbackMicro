#pragma once
#include <Arduino.h>

namespace actuators {

// Configure pins, stop everything, start the PCA9685 and home the servos.
// Returns false if the PCA9685 does not answer (ERMs and motor still work).
bool begin();
bool servosAvailable();

void setServo(uint8_t idx, float deg);  // 0..180
void setErm(uint8_t idx, float level);  // 0..1, scaled to cfg::ERM_MAX_DUTY
void setMotor(float speed);             // -1..1, sign = direction, 0 = short brake
void stopHaptics();                     // ERMs and motor off; servos hold position

}  // namespace actuators
