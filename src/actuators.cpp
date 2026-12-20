#include "actuators.h"

#include <Adafruit_PWMServoDriver.h>
#include <Wire.h>

#include "config.h"

namespace actuators {
namespace {

Adafruit_PWMServoDriver pca(cfg::PCA_ADDR);
bool pcaOk = false;
uint16_t servoUs[cfg::NUM_SERVOS] = {};  // last value sent; skip identical I2C writes

int toPwm(float fraction) { return (int)(fraction * 255.0f + 0.5f); }

}  // namespace

bool begin() {
  for (uint8_t i = 0; i < cfg::NUM_ERMS; i++) pinMode(cfg::ERM_PIN[i], OUTPUT);
  pinMode(cfg::MOT_DIR, OUTPUT);
  pinMode(cfg::MOT_PWM, OUTPUT);
  stopHaptics();

  Wire.begin(cfg::I2C_SDA, cfg::I2C_SCL);
  pcaOk = pca.begin();
  Wire.setClock(cfg::I2C_CLOCK_HZ);
  if (!pcaOk) return false;

  pca.setOscillatorFrequency(cfg::PCA_OSC_HZ);
  pca.setPWMFreq(cfg::SERVO_FREQ_HZ);
  delay(10);
  // One servo at a time: simultaneous start-up surges can brown out USB power.
  for (uint8_t i = 0; i < cfg::NUM_SERVOS; i++) {
    setServo(i, cfg::SERVO_HOME_DEG);
    delay(cfg::SERVO_STAGGER_MS);
  }
  return true;
}

bool servosAvailable() { return pcaOk; }

void setServo(uint8_t idx, float deg) {
  if (!pcaOk || idx >= cfg::NUM_SERVOS) return;
  deg = constrain(deg, 0.0f, 180.0f);
  uint16_t us = cfg::SERVO_MIN_US + (uint16_t)((cfg::SERVO_MAX_US - cfg::SERVO_MIN_US) * deg / 180.0f);
  if (us == servoUs[idx]) return;
  servoUs[idx] = us;
  pca.writeMicroseconds(cfg::SERVO_CH[idx], us);
}

void setErm(uint8_t idx, float level) {
  if (idx >= cfg::NUM_ERMS) return;
  level = constrain(level, 0.0f, 1.0f);
  analogWrite(cfg::ERM_PIN[idx], toPwm(level * cfg::ERM_MAX_DUTY));
}

// The DRI0044 drives its two direction inputs from one DIR pin (on-board inverter),
// so PWM 0 is always a short brake; there is no coast. Swap the motor wires if
// "positive" spins the wrong way.
void setMotor(float speed) {
  speed = constrain(speed, -1.0f, 1.0f);
  digitalWrite(cfg::MOT_DIR, speed >= 0 ? HIGH : LOW);
  analogWrite(cfg::MOT_PWM, toPwm(fabsf(speed)));
}

void stopHaptics() {
  for (uint8_t i = 0; i < cfg::NUM_ERMS; i++) setErm(i, 0);
  setMotor(0);
}

}  // namespace actuators
