#pragma once
#include "frame_reader.h"

namespace encoding {

float pressureToErmLevel(float pressure);  // -> 0..1
float wristToServoDeg(float wristDeg);     // -> servo degrees

// Drive the ERMs and servos from one frame.
void apply(const Frame& frame);

}  // namespace encoding
