// HRI Feedback Micro - actuator board firmware (Seeed XIAO ESP32-C3)
//
// A host simulation streams frames over USB serial or Bluetooth LE (~200 Hz): fingertip
// pressure -> ERM vibration, wrist angle -> servo position. Both links are always listening.
//   Frame format:  src/frame_reader.h
//   BLE link:      Nordic UART Service via the core's BLEStream; host writes frame bytes to
//                  RX 6E400002-B5A3-F393-E0A9-E50E24DCCA9E (test sender: tools/ble_send.py)
//   Encoding:      src/encoding.cpp, limits in src/config.h
//   Wiring:        hardware/README.md
#include <Arduino.h>
#include <BLE.h>

#include "actuators.h"
#include "config.h"
#include "encoding.h"
#include "frame_reader.h"

BLEStream ble(cfg::BLE_RX_BUFFER);  // advertises again by itself after a disconnect
FrameReader usbHost(Serial);
FrameReader bleHost(ble);
uint32_t lastFrameMs = 0;
bool hapticsOn = false;

// No frames (link lost, sim paused or crashed): stop vibrating, servos hold.
void frameWatchdog() {
  if (hapticsOn && millis() - lastFrameMs > cfg::FRAME_TIMEOUT_MS) {
    actuators::stopHaptics();
    hapticsOn = false;
  }
}

// Once per second on USB, e.g. "usb 0 Hz  ble 198 Hz (connected)  lost 3  crc 0  servos 1".
// Skipped if nobody is listening. If the host sends over USB it must ignore these lines.
void printStats() {
  static uint32_t lastMs = 0, lastUsb = 0, lastBle = 0;
  if (!cfg::USB_STATS || millis() - lastMs < 1000) return;
  lastMs = millis();

  const LinkStats& u = usbHost.stats();
  const LinkStats& b = bleHost.stats();
  char line[96];
  int n = snprintf(line, sizeof(line), "usb %lu Hz  ble %lu Hz (%s)  lost %lu  crc %lu  servos %d\n",
                   (unsigned long)(u.frames - lastUsb), (unsigned long)(b.frames - lastBle),
                   ble.isConnected() ? "connected" : "advertising", (unsigned long)(u.lost + b.lost),
                   (unsigned long)(u.crcErrors + b.crcErrors), actuators::servosAvailable() ? 1 : 0);
  lastUsb = u.frames;
  lastBle = b.frames;
  if (Serial.availableForWrite() >= n) Serial.write(line, n);
}

void setup() {
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);  // never block on USB writes when no host is reading
  actuators::begin();
  if (!ble.begin(cfg::BLE_NAME)) Serial.println("BLE failed to start; USB link still works");
}

void loop() {
  Frame frame;
  bool got = usbHost.poll(frame);
  if (bleHost.poll(frame)) got = true;  // use one link at a time; if both send, BLE wins
  if (got) {
    encoding::apply(frame);
    lastFrameMs = millis();
    hapticsOn = true;
  }
  frameWatchdog();
  printStats();
}
