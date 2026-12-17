// Rules of the poultry node: fan, heat lamp and lights of one coop (SRS section 3.3).
//
// The same rules as PoultryNode in simulator/farm.py; where the firmware is stricter, the comment says why.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "node_core.h"

namespace poultry {

using namespace sfms;

enum Output { FAN, HEAT_LAMP, LIGHTS, OUTPUT_COUNT };
enum Metric { M_AIR, M_HUMIDITY, M_BROODER, M_WATER, METRIC_COUNT };
enum Failsafe { F_AIR_SENSOR, F_FAN_HOT, F_BROODER_PROBE, F_BROODER_HOT, F_AIR_HOT, FAILSAFE_COUNT };

// ---- settings sent by the server (Appendix B) ----
struct Step {
    int day;
    double setpoint;
};

struct Config {
    int version = 0;
    double fan_on = 32, fan_off = 30, lamp_setpoint = 32, light_hours = 16;
    bool fan_on_fault = true;
    int lights_on = 5 * 60;                   // minutes after midnight
    uint64_t brooder_probe = 0, water_probe = 0;  // DS18B20 address, 0: chosen by the node
    bool brooding = false;
    int64_t brooding_start = -1;  // days since 1970, -1: not set
    std::vector<Step> steps;      // in the order of the days

    int8_t pin[OUTPUT_COUNT] = {23, 25, 26};                  // -1: disabled
    int8_t probe_pin = 4;                                     // both probes share one cable
    bool measured[METRIC_COUNT] = {true, true, true, true};  // false: disabled

    bool same_pins(const Config& other) const;
};

// Reads the settings over the values already in `config`. Returns false, with `config` unchanged, when any value is
// outside its limits.
bool parse_config(const cJSON* body, Config& config);
std::string config_json(const Config& config);
std::string rom_text(uint64_t rom);

// ---- inputs ----
// A DS18B20 address as a number. Written as 16 hexadecimal digits it starts with the family 28.
struct Probe {
    uint64_t rom = 0;
    Sample value;
};
constexpr int MAX_PROBES = 8;

struct Inputs {
    Sample temperature, humidity;
    Probe probes[MAX_PROBES];  // every probe that was seen since the start
    int probe_count = 0;
};

constexpr double CUT_OFF = 38;  // fixed in firmware (FR-POULTRY-09)

class PoultryNode : public BaseNode {
public:
    explicit PoultryNode(const Start& start);

    void tick(uint32_t dt_ms, const Inputs& in);
    bool on(Output output) const { return on_[output]; }
    double reading(Metric metric) const { return reading_[metric]; }  // NAN: fault
    const Config& config() const { return config_; }

private:
    void sample(const Inputs& in);
    void choose_probes(const Inputs& in);
    void update_setpoint();
    bool lights_planned() const;
    void control(uint32_t dt);
    void drive(Output output, bool automatic, const char* source);
    void publish_readings();
    bool fan_forced() const { return fan_rule_ || (failsafe_[F_AIR_SENSOR] && config_.fan_on_fault); }
    bool lamp_blocked() const { return !sampled_ || failsafe_[F_BROODER_PROBE] || failsafe_[F_BROODER_HOT] || failsafe_[F_AIR_HOT]; }

    int config_version() const override { return config_.version; }
    bool configure(const cJSON* body) override;
    const char* execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data) override;
    void maintenance_changed() override;
    std::string broken_sensors() const override;
    void after_command() override { control(0); }
    void add_state(cJSON* body) const override;
    std::string state_key() const override;

    struct Override {
        bool on = false;
        int32_t left_ms = 0;  // 0: automatic control
    };

    Config config_;
    double reading_[METRIC_COUNT];
    bool sampled_ = false;  // false until the sensors had time to answer
    int32_t sample_in_ms_, publish_in_ms_;
    uint32_t air_lost_ms_ = 0;
    bool fan_rule_ = false, lamp_rule_ = false;
    Override override_[OUTPUT_COUNT];
    // Everything is OFF at boot
    bool on_[OUTPUT_COUNT] = {};
    const char* source_[OUTPUT_COUNT] = {"auto", "auto", "auto"};
    bool failsafe_[FAILSAFE_COUNT] = {};

    double setpoint_ = 0, programme_setpoint_;  // programme_setpoint_: stored for a start without a clock, NAN: none
    uint64_t auto_brooder_ = 0, auto_water_ = 0;  // stored, see choose_probes()
    uint64_t found_[MAX_PROBES] = {};
    int found_count_ = 0;
};

}  // namespace poultry
