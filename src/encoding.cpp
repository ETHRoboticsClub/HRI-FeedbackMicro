#include "encoding.h"

#include <math.h>

#include "actuators.h"
#include "config.h"

namespace encoding {
namespace {

// Linear map of x from [inLo, inHi] to [outLo, outHi], clamped. NaN/inf -> outLo.
float mapClamped(float x, float inLo, float inHi, float outLo, float outHi) {
  if (!isfinite(x)) return outLo;
  float t = (x - inLo) / (inHi - inLo);
  t = constrain(t, 0.0f, 1.0f);
  return outLo + t * (outHi - outLo);
}

}  // namespace

float pressureToErmLevel(float pressure) {
  return mapClamped(pressure, cfg::PRESSURE_MIN, cfg::PRESSURE_MAX, 0.0f, 1.0f);
}

float wristToServoDeg(float wristDeg) {
  if (!isfinite(wristDeg)) return cfg::SERVO_HOME_DEG;
  return mapClamped(wristDeg, cfg::WRIST_MIN_DEG, cfg::WRIST_MAX_DEG, cfg::SERVO_MIN_DEG, cfg::SERVO_MAX_DEG);
}

void apply(const Frame& frame) {
  for (uint8_t i = 0; i < cfg::NUM_ERMS; i++) actuators::setErm(i, pressureToErmLevel(frame.pressure[i]));
  for (uint8_t j = 0; j < cfg::NUM_SERVOS; j++) actuators::setServo(j, wristToServoDeg(frame.wristDeg[j]));
}

}  // namespace encoding
