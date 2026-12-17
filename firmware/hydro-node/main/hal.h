// Pins, sensors and outputs of the node.
#pragma once

#include "hydro_core.h"

namespace hal {

// Lets go of every possible output pin, so that the external resistors switch everything OFF. A crash, the watchdog
// and a normal restart reset only the processor: without this call the pins would stay ON until start() (NFR-REL-12).
void release_outputs();
// Switches every output OFF, then starts the sensors. Call once, with the stored channels.
void start(const hydro::Channels& channels);
void read(hydro::Inputs& inputs);
// A dosing output also has its own timer, which ends the pulse even when the control loop is late.
void write(const hydro::Outputs& outputs);
void all_off();

#if CONFIG_SFMS_BENCH
bool bench_input(const char* name, const char* value);
#endif

}  // namespace hal
