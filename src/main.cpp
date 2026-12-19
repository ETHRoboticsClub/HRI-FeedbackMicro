#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

Adafruit_PWMServoDriver pca(0x40);
bool pcaOk = false;   // servos are skipped if the PCA9685 is not answering

// ---- pin / channel map (keep in sync with the schematic)
const uint8_t SERVO_CH[2] = {0, 1};          // PCA9685 channels
const uint8_t ERM_PIN[4]  = {3, 5, 6, 9};    // Arduino PWM pins
const uint8_t MOT_DIR     = 10;              // DRI0044 DIR1 (board inverts it for AIN1)
const uint8_t MOT_PWM     = 11;              // DRI0044 PWM1, Arduino PWM pin

// ---- tuning
const float    SERVO_FREQ_HZ = 50.0;   // PCA9685 now only drives servos
const uint16_t SERVO_MIN_US  = 500;    // check your servo's datasheet
const uint16_t SERVO_MAX_US  = 2500;
const float    ERM_MAX_DUTY  = 0.50;   // USB power: keep low (0.70 is fine on a separate 5 V supply)
const uint16_t SERVO_STAGGER_MS = 600; // pause between servo starts to avoid a 5V dip
const int      FSR_PIN       = A0;
const int      FSR_THRESHOLD = 20;

// angle in degrees, 0..180
void setServo(uint8_t idx, float angle) {
  angle = constrain(angle, 0.0f, 180.0f);
  uint16_t us = SERVO_MIN_US + (uint16_t)((SERVO_MAX_US - SERVO_MIN_US) * angle / 180.0f);
  if (pcaOk) pca.writeMicroseconds(SERVO_CH[idx], us);
}

// intensity 0..1 (scaled to ERM_MAX_DUTY)
void setErm(uint8_t idx, float intensity) {
  intensity = constrain(intensity, 0.0f, 1.0f);
  analogWrite(ERM_PIN[idx], (int)(intensity * ERM_MAX_DUTY * 255.0f + 0.5f));
}

// speed -1..1 (sign = direction). On the DRI0044 the two direction inputs are always
// opposite (on-board inverter), so speed 0 = PWM low = short brake; there is no coast.
// Swap the motor wires (or the sign) if "positive" spins the wrong way.
void setMotor(float speed) {
  speed = constrain(speed, -1.0f, 1.0f);
  digitalWrite(MOT_DIR, speed >= 0 ? HIGH : LOW);
  analogWrite(MOT_PWM, (int)(fabsf(speed) * 255.0f + 0.5f));
}

void setup() {
  Serial.begin(9600);

  for (uint8_t i = 0; i < 4; i++) pinMode(ERM_PIN[i], OUTPUT);
  pinMode(MOT_DIR, OUTPUT);
  pinMode(MOT_PWM, OUTPUT);
  for (uint8_t i = 0; i < 4; i++) setErm(i, 0);
  setMotor(0);

  Wire.begin();
  if (!pca.begin()) {
    // keep running so the ERMs still work; loop() keeps reporting the problem
    Serial.println("PCA9685 not found - check SDA/SCL/5V/GND");
  } else {
    pcaOk = true;
    pca.setOscillatorFrequency(27000000);  // calibrate if servo positions are off
    pca.setPWMFreq(SERVO_FREQ_HZ);
    delay(10);
    // start servos one at a time: two simultaneous start-up surges can brown out USB power
    setServo(0, 90);
    delay(SERVO_STAGGER_MS);
    setServo(1, 90);
    delay(SERVO_STAGGER_MS);
  }
}

void loop() {
  int force = analogRead(FSR_PIN);  // 0..1023 (R4: 10-bit default)
  float intensity = 0;
  if (force > FSR_THRESHOLD) {
    intensity = (float)(force - FSR_THRESHOLD) / (1023 - FSR_THRESHOLD);
  }
  for (uint8_t i = 0; i < 4; i++) setErm(i, intensity);

  Serial.print("force: "); Serial.print(force);
  Serial.print("  intensity: "); Serial.print(intensity, 2);
  Serial.println(pcaOk ? "" : "  [PCA9685 not found: servos off]");
  delay(20);
}
