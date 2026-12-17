// Rules of the house node: lamps, fans and high-power appliances (SRS section 3.2).
//
// The same rules as HouseNode in simulator/farm.py. Air conditioners are not supported yet (OI-07).
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "node_core.h"

namespace house {

using namespace sfms;

enum Kind { LAMP, FAN, APPLIANCE, KIND_COUNT };

struct OutputSpec {
    std::string key;  // "lamp_1": its name in messages
    Kind kind = LAMP;
    int8_t pin = -1, button = -1;  // button: contact to GND, only for a lamp or fan
    int max_runtime_sec = 0;       // only for an appliance
    bool restore = false;          // only for a lamp or fan: return to the last state after a power cut
};

struct Config {
    int version = 0;
    std::vector<OutputSpec> outputs;  // empty until the server sends them
};

constexpr int MAX_OUTPUTS = 14;
constexpr int MAX_RUNTIME_SEC = 7200;  // fixed in firmware (FR-HOUSE-09)
constexpr int MAX_TIMER_SEC = 86400;

// Returns false, with `config` unchanged, when any value is not allowed
bool parse_config(const cJSON* body, Config& config);
std::string config_json(const Config& config);

class HouseNode : public BaseNode {
public:
    explicit HouseNode(const Start& start);

    // `closed`: bit N is set while the contact on GPIO N is closed
    void tick(uint32_t dt_ms, uint64_t closed);
    // Bit N is set while the output on GPIO N must be ON
    uint64_t on_pins() const;
    const Config& config() const { return config_; }

private:
    struct Output {
        OutputSpec spec;
        bool on = false;
        const char* source = "boot";
        int32_t left_ms = 0;  // 0: no timer
        bool full = false;    // runs for the maximum time, so its end is a cut-off
        bool cutoff = false;
        // A contact that is already closed at the start must open first, so a stuck button does nothing
        bool contact = true, pressed = true;
        uint32_t contact_ms = 0;
    };

    void apply(const std::string& last);
    void set(Output& output, bool on, const char* source, int32_t ms = 0);
    void save_last();
    void press(Output& output);
    void buttons(uint32_t dt, uint64_t closed);

    int config_version() const override { return config_.version; }
    bool configure(const cJSON* body) override;
    const char* execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data) override;
    void maintenance_changed() override;
    void update_started() override;
    void add_state(cJSON* body) const override;
    std::string state_key() const override;

    Config config_;
    std::vector<Output> outputs_;
    std::string last_;  // stored: names of the outputs that return after a power cut, each with a space before and after
};

}  // namespace house
