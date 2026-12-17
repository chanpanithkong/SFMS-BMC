// Commands on the USB serial port, for installation and checks.
#pragma once

#include "hydro_core.h"

namespace console {

void start();
void publish(const hydro::HydroNode& node);  // keeps a copy of the state for `show`
void stall_if_asked();                       // test build only

}  // namespace console
