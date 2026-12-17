// New firmware over the local network (FR-ADMIN-13). ESP-IDF checks the signature, which covers the version and the
// type of node, and the bootloader returns to the old firmware when the new one is not accepted.
#pragma once

#include <string>

#include "node_core.h"

namespace ota {

bool on_trial();                                               // this start is the first one of a new firmware
void start(const sfms::Update& update, const std::string& server);  // downloads and checks in its own task
bool finished(const char*& reason);                            // true once; null: the image is good
bool activate();                                               // the next start uses the new image
void accept();
[[noreturn]] void go_back();                                   // restarts with the old firmware

}  // namespace ota
