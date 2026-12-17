// Values in flash (NVS). NVS writes the new value before it deletes the old one, so a power cut keeps one of them.
#pragma once

#include "hydro_core.h"
#include "nvs.h"

class FlashStore : public hydro::Store {
public:
    bool open(const char* partition, const char* name);
    hydro::Load load(const char* key, std::string& value) override;
    bool save(const char* key, const std::string& value) override;
    bool erase(const char* key) override;
    bool erase_all();

private:
    nvs_handle_t handle_ = 0;
};

namespace storage {

extern FlashStore settings;  // configuration, calibration, dosing totals
extern FlashStore events;    // records that the server has not confirmed
extern FlashStore access;    // Wi-Fi and broker logins

void start();         // settings and logins
void start_events();  // may take longer; the control loop does not wait for it
bool events_ready();

}  // namespace storage
