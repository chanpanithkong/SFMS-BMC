// The air sensor and the DS18B20 probes of the poultry node. Each has its own task, so a slow or broken sensor
// never delays the control loop (NFR-REL-10).
#pragma once

#include "poultry_core.h"

namespace sensors {

void start(const poultry::Config& config);
void read(poultry::Inputs& inputs);

#if CONFIG_SFMS_BENCH
bool bench_input(const char* name, const char* value);
#endif

}  // namespace sensors
