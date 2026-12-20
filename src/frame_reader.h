#pragma once
#include <Arduino.h>

#include "config.h"

// One simulation step, as sent by the host.
struct Frame {
  uint8_t seq;
  float pressure[cfg::NUM_ERMS];    // one per ERM
  float wristDeg[cfg::NUM_SERVOS];  // one per servo
};

// Binary frame on the wire (little-endian), 30 bytes:
//   0xAA 0x55 | type 0x01 | seq u8 | pressure f32 x4 | wrist f32 x2 | crc16
// crc16: CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) over type..last payload byte,
// i.e. Python's binascii.crc_hqx(body, 0xFFFF).
namespace wire {
constexpr uint8_t SYNC0 = 0xAA;
constexpr uint8_t SYNC1 = 0x55;
constexpr uint8_t TYPE_FEEDBACK = 0x01;
constexpr uint8_t PAYLOAD_LEN = sizeof(float) * (cfg::NUM_ERMS + cfg::NUM_SERVOS);
constexpr uint8_t BODY_LEN = 2 + PAYLOAD_LEN;  // type + seq + payload
}  // namespace wire

struct LinkStats {
  uint32_t frames = 0;     // valid frames
  uint32_t crcErrors = 0;  // corrupted frames
  uint32_t lost = 0;       // gaps in seq
};

// Reassembles frames from a byte stream and resynchronises after corruption.
class FrameReader {
 public:
  explicit FrameReader(Stream& io) : io_(io) {}

  // Read all pending bytes. Returns true if at least one valid frame arrived;
  // `out` then holds the newest one (older frames in a burst are skipped).
  bool poll(Frame& out);
  const LinkStats& stats() const { return stats_; }

 private:
  enum class State : uint8_t { Sync0, Sync1, Body, CrcLo, CrcHi };

  bool feed(uint8_t b, Frame& out);
  bool decode(Frame& out);
  bool rescan(Frame& out);

  Stream& io_;
  State state_ = State::Sync0;
  uint8_t body_[wire::BODY_LEN + 2];  // body + crc16
  uint8_t len_ = 0;
  bool haveSeq_ = false;
  uint8_t lastSeq_ = 0;
  LinkStats stats_;
};
