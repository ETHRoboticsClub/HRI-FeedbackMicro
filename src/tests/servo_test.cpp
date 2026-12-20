// Servo bench test: checks the PCA9685 and servos without the host simulation.
// Flash and open the monitor with:  make servo-test   (115200 baud)
//
// At start-up: scans I2C and reports whether the PCA9685 answers at 0x40.
// Then it sweeps each servo in turn, slowly between 45 and 135 deg.
// Type a command and press Enter (any command stops the sweep):
//   <servo> <deg>    e.g. "0 90"     servo 0 or 1 to 0..180 deg
//   u <servo> <us>   e.g. "u 1 1500" raw pulse width in microseconds
//   off              stop the pulses (servos go limp)
//   sweep            restart the sweep
//   scan             scan the I2C bus again
#include <Adafruit_PWMServoDriver.h>
#include <Arduino.h>
#include <Wire.h>

#include "../config.h"

namespace {

Adafruit_PWMServoDriver pca(cfg::PCA_ADDR);
bool sweeping = true;

bool scanI2c() {
  Serial.println("I2C scan:");
  bool found = false;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.print("  found 0x");
      Serial.println(addr, HEX);
      if (addr == cfg::PCA_ADDR) found = true;
    }
  }
  if (found) {
    Serial.println("  PCA9685 OK at 0x40 (0x70 is its all-call address, also normal)");
  } else {
    Serial.println("  PCA9685 NOT found. Check: VCC to 3V3, GND, SDA to D4, SCL to D5,");
    Serial.println("  address jumpers A0-A5 all open. Nothing found at all = wiring or power.");
  }
  return found;
}

uint16_t degToUs(float deg) {
  deg = constrain(deg, 0.0f, 180.0f);
  return cfg::SERVO_MIN_US + (uint16_t)((cfg::SERVO_MAX_US - cfg::SERVO_MIN_US) * deg / 180.0f);
}

void writeUs(uint8_t servo, uint16_t us) {
  if (servo >= cfg::NUM_SERVOS) {
    Serial.println("servo must be 0 or 1");
    return;
  }
  us = constrain(us, (uint16_t)400, (uint16_t)2600);
  pca.writeMicroseconds(cfg::SERVO_CH[servo], us);
  Serial.print("servo ");
  Serial.print(servo);
  Serial.print(" (CH");
  Serial.print(cfg::SERVO_CH[servo]);
  Serial.print(") -> ");
  Serial.print(us);
  Serial.println(" us");
}

void handleLine(char* line) {
  int a, b;
  if (strcmp(line, "sweep") == 0) {
    sweeping = true;
    Serial.println("sweep on");
  } else if (strcmp(line, "scan") == 0) {
    scanI2c();
  } else if (strcmp(line, "off") == 0) {
    sweeping = false;
    for (uint8_t i = 0; i < cfg::NUM_SERVOS; i++) pca.setPWM(cfg::SERVO_CH[i], 0, 0);
    Serial.println("pulses off");
  } else if (sscanf(line, "u %d %d", &a, &b) == 2) {
    sweeping = false;
    writeUs((uint8_t)a, (uint16_t)b);
  } else if (sscanf(line, "%d %d", &a, &b) == 2) {
    sweeping = false;
    writeUs((uint8_t)a, degToUs((float)b));
  } else if (line[0] != '\0') {
    Serial.println("commands: '<servo> <deg>', 'u <servo> <us>', 'off', 'sweep', 'scan'");
  }
}

void readSerial() {
  static char buf[32];
  static uint8_t len = 0;
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      buf[len] = '\0';
      handleLine(buf);
      len = 0;
    } else if (len < sizeof(buf) - 1) {
      buf[len++] = c;
    }
  }
}

// One servo at a time, 45..135 deg, so the USB supply only carries one moving servo.
void sweepStep() {
  static uint32_t lastMs = 0;
  static uint8_t servo = 0;
  static float deg = 90.0f;
  static float dir = 1.0f;
  if (!sweeping || millis() - lastMs < 20) return;
  lastMs = millis();

  deg += dir * 1.0f;
  pca.writeMicroseconds(cfg::SERVO_CH[servo], degToUs(deg));
  if (deg >= 135.0f) dir = -1.0f;
  if (deg <= 45.0f && dir < 0) {
    dir = 1.0f;
    pca.writeMicroseconds(cfg::SERVO_CH[servo], degToUs(90.0f));
    servo = (servo + 1) % cfg::NUM_SERVOS;
    deg = 90.0f;
    Serial.print("sweeping servo ");
    Serial.println(servo);
  }
}

}  // namespace

void setup() {
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);
  while (!Serial && millis() < 3000) {
  }
  Serial.println("\n== servo test ==");

  Wire.begin(cfg::I2C_SDA, cfg::I2C_SCL);
  Wire.setClock(100000);  // slow and safe for the test
  scanI2c();

  pca.begin();
  pca.setOscillatorFrequency(cfg::PCA_OSC_HZ);
  pca.setPWMFreq(cfg::SERVO_FREQ_HZ);
  delay(10);
  Serial.println("Servos need 5V on the PCA9685 V+ screw terminal (VCC only powers the chip).");
  Serial.println("sweeping servo 0 (type 'off' or '<servo> <deg>' to stop)");
}

void loop() {
  readSerial();
  sweepStep();
}
