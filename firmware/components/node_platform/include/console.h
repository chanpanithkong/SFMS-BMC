// Commands on the USB serial port, for installation and checks.
#pragma once

#include "app.h"

namespace console {

void start(Board& board);
void publish(const sfms::BaseNode& node);  // keeps a copy of the state for `show`
void stall_if_asked();                       // test build only

}  // namespace console
