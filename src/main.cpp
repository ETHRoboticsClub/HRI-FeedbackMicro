// HRI Feedback Micro - actuator board firmware (Seeed XIAO ESP32-C3)
//
// A host simulation streams frames over USB or Bluetooth (~200 Hz): fingertip pressure -> ERM
// vibration, wrist angle -> servo position.
//   Frame format:  src/frame_reader.h
//   Encoding:      src/encoding.cpp, limits in src/config.h
//   Wiring:        hardware/README.md
#include <Arduino.h>

#include "actuators.h"
#include "config.h"
#include "encoding.h"
#include "frame_reader.h"

FrameReader host(cfg::HOST_OVER_BLUETOOTH ? static_cast<Stream&>(Serial1) : static_cast<Stream&>(Serial));
uint32_t lastFrameMs = 0;
bool hapticsOn = false;

// No frames (link lost, sim paused or crashed): stop vibrating, servos hold.
void frameWatchdog() {
  if (hapticsOn && millis() - lastFrameMs > cfg::FRAME_TIMEOUT_MS) {
    actuators::stopHaptics();
    hapticsOn = false;
  }
}

// Once per second on USB: "frames/s lost crc_errors servos_ok". Skipped if nobody is listening.
void printStats() {
  static uint32_t lastMs = 0, lastFrames = 0;
  if (!cfg::USB_STATS || millis() - lastMs < 1000) return;
  lastMs = millis();

  const LinkStats& s = host.stats();
  char line[64];
  int n = snprintf(line, sizeof(line), "rate %lu Hz  lost %lu  crc %lu  servos %d\n",
                   (unsigned long)(s.frames - lastFrames), (unsigned long)s.lost,
                   (unsigned long)s.crcErrors, actuators::servosAvailable() ? 1 : 0);
  lastFrames = s.frames;
  if (Serial.availableForWrite() >= n) Serial.write(line, n);
}

void setup() {
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);  // never block on USB writes when no host is reading
  if (cfg::HOST_OVER_BLUETOOTH) Serial1.begin(cfg::BT_BAUD, SERIAL_8N1, cfg::BT_RX_PIN, cfg::BT_TX_PIN);
  actuators::begin();
}

void loop() {
  Frame frame;
  if (host.poll(frame)) {
    encoding::apply(frame);
    lastFrameMs = millis();
    hapticsOn = true;
  }
  frameWatchdog();
  printStats();
}
