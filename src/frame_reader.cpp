#include "frame_reader.h"

#include <string.h>

namespace {

uint16_t crc16(const uint8_t* data, size_t len) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < len; i++) {
    crc ^= (uint16_t)data[i] << 8;
    for (uint8_t bit = 0; bit < 8; bit++) crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
  }
  return crc;
}

}  // namespace

bool FrameReader::poll(Frame& out) {
  bool got = false;
  while (io_.available() > 0) {
    if (feed((uint8_t)io_.read(), out)) got = true;
  }
  return got;
}

bool FrameReader::feed(uint8_t b, Frame& out) {
  switch (state_) {
    case State::Sync0:
      if (b == wire::SYNC0) state_ = State::Sync1;
      return false;
    case State::Sync1:
      if (b == wire::SYNC1) {
        state_ = State::Body;
        len_ = 0;
      } else if (b != wire::SYNC0) {
        state_ = State::Sync0;
      }
      return false;
    case State::Body:
      body_[len_++] = b;
      if (len_ == wire::BODY_LEN) state_ = State::CrcLo;
      return false;
    case State::CrcLo:
      body_[len_++] = b;
      state_ = State::CrcHi;
      return false;
    case State::CrcHi: {
      body_[len_++] = b;
      state_ = State::Sync0;
      const uint16_t crc = (uint16_t)(body_[wire::BODY_LEN] | (b << 8));
      if (crc == crc16(body_, wire::BODY_LEN) && body_[0] == wire::TYPE_FEEDBACK) return decode(out);
      stats_.crcErrors++;
      return rescan(out);
    }
  }
  return false;
}

// After a bad frame, the real start of the next frame may already be in the buffer
// (false sync on a corrupted stream). Feed the buffered bytes again to find it.
bool FrameReader::rescan(Frame& out) {
  uint8_t bytes[sizeof(body_)];
  memcpy(bytes, body_, sizeof(body_));
  bool got = false;
  for (uint8_t b : bytes) {
    if (feed(b, out)) got = true;
  }
  return got;
}

bool FrameReader::decode(Frame& out) {
  out.seq = body_[1];
  const uint8_t* p = body_ + 2;
  memcpy(out.pressure, p, sizeof(out.pressure));  // the ESP32-C3 is little-endian, like the host
  memcpy(out.wristDeg, p + sizeof(out.pressure), sizeof(out.wristDeg));

  if (haveSeq_) stats_.lost += (uint8_t)(out.seq - lastSeq_ - 1);
  haveSeq_ = true;
  lastSeq_ = out.seq;
  stats_.frames++;
  return true;
}
