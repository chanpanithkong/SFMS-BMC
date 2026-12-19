// Rules of the irrigation node: beds watered through normally-closed valves, from a pump or from mains pressure
// (SRS section 3.9).
//
// The same rules as IrrigationNode in simulator/irrigation.py. The water source, the beds, the probes and the way each
// bed is watered are settings; the safety rules hold for every combination.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <vector>

#include "node_core.h"

namespace irrigation {

using namespace sfms;

constexpr int MAX_BEDS = 12, MAX_PROBES = 6, MAX_TIMES = 4;
constexpr int MAX_RUN_MIN = 120;  // fixed in firmware, also with damaged settings (FR-IRR-31)
constexpr int MAX_DAILY_MIN = 240;
constexpr int DRY_RAW = 2800, WET_RAW = 1200;  // probe readings (12-bit ADC) before a calibration
constexpr int MIN_GAP = 410;                   // 10 % of the ADC range (FR-IRR-37)

enum Mode { TIMER, MOISTURE, MOISTURE_TIMER };

struct StartTime {
    int at = 0;        // minute of the day
    uint8_t days = 0;  // bit 1 = Monday to bit 7 = Sunday
    int minutes = 0;
};

struct BedSpec {
    std::string key;  // "bed_1": its name in messages
    int8_t pin = -1;
    Mode mode = TIMER;
    int probe = -1;  // index in Config::probes, or -1
    int run_limit_min = 30, daily_limit_min = 60;
    std::vector<StartTime> times;
    int start_pct = 35, stop_pct = 55, rest_min = 120, from = 5 * 60, to = 19 * 60;
    int cycle_on_min = 0, cycle_off_min = 10;  // cycle and soak; 0 minutes ON: off
};

struct ProbeSpec {
    std::string key;  // "moisture_1"
    int8_t pin = -1;
};

struct Config {
    int version = 0;
    bool pump_source = false;  // false: mains pressure
    int beds_at_once = 1, rain_hold_h = 6;
    int8_t pump = -1, main_valve = -1, float_pin = -1, flow = -1, rain = -1;  // -1: not fitted
    std::vector<ProbeSpec> probes;
    std::vector<BedSpec> beds;
};

// What the board reads before each step
struct Inputs {
    bool water = true;  // float switch: water in the tank. A cut cable reads false.
    bool flow = false;
    bool rain = false;
    Sample probe[MAX_PROBES];  // raw readings, in the order of Config::probes
};

// Returns false, with `config` unchanged, when any value is not allowed
bool parse_config(const cJSON* body, Config& config);
std::string config_json(const Config& config);

class IrrigationNode : public BaseNode {
public:
    explicit IrrigationNode(const Start& start);

    void tick(uint32_t dt_ms, const Inputs& inputs);
    uint64_t on_pins() const;  // bit N is set while the output on GPIO N must be ON
    const Config& config() const { return config_; }

private:
    enum Phase { QUEUED, OPENING, WATERING, CLOSING, SOAKING };
    struct Run {
        std::string bed;
        const char* trigger;
        int32_t planned_ms;
        bool limited;
        double before;  // moisture at the start, NAN without a probe
        uint32_t asked;  // order of the requests
        Phase phase = QUEUED;
        int32_t phase_left_ms = 0, watered_ms = 0, cycle_left_ms = 0, dry_ms = 0;
        const char* result = nullptr;  // set when it must stop
        const char* reason = nullptr;
    };

    void decide(uint32_t dt, const Inputs& inputs);
    const BedSpec* bed(const std::string& key) const;
    double moisture_of(const BedSpec& spec) const;  // NAN: no probe or a faulty one
    int64_t today();
    int32_t used_ms(const std::string& key);
    const char* blocked(const BedSpec& spec, const char* trigger);
    void starts();
    const char* start(const BedSpec& spec, const char* trigger, int32_t ms);
    void run(uint32_t dt);
    void phase(Run& run, Phase phase);
    void end(size_t index);
    void stop(const std::string& key, const char* result, const char* reason);
    void save_running();
    void save_used();
    void record(const std::string& bed, const char* trigger, const char* result, int32_t watered_ms, int32_t planned_ms, double before,
                double after, const char* reason);
    const char* calibrate(const std::string& probe, const char* point, cJSON* data);
    bool valve_open(const std::string& key) const;
    bool any_valve_open() const;
    bool pumping() const;
    int slots() const { return config_.pump_source ? 1 : config_.beds_at_once; }

    int config_version() const override { return config_.version; }
    bool configure(const cJSON* body) override;
    const char* execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data) override;
    void maintenance_changed() override;
    void after_command() override { decide(0, last_); }
    void update_started() override { stop("", "stopped", "update"); }
    std::string broken_sensors() const override;
    void add_state(cJSON* body) const override;
    std::string state_key() const override;

    Config config_;
    Inputs last_;
    std::vector<Run> runs_;
    uint32_t asked_ = 0;
    std::map<std::string, double> moisture_;  // probe -> percent, NAN when faulty
    std::map<std::string, int> below_;          // bed -> readings below the start level in a row
    std::map<std::string, int64_t> last_end_;   // bed -> uptime in ms at the end of its last run
    std::map<std::string, int64_t> timer_done_; // "bed index" -> minute number of the last start
    int64_t boot_minute_ = -1;
    int64_t uptime_ms_ = 0;
    int32_t water_ms_ = 60000;
    bool tank_low_ = false;
    bool leak_ = false;
    int32_t leak_ms_ = 0;  // time in which the flow did not agree with leak_
    int32_t rain_left_ms_ = 0;
    int32_t sample_in_ = 0, publish_in_ = 2000, save_in_ = 300000;  // ms
    // stored
    std::map<std::string, std::pair<int, int>> cal_;  // probe -> dry, wet
    std::map<std::string, int> dry_raw_;              // first calibration step
    int64_t used_day_ = -1;
    std::map<std::string, int32_t> used_;  // bed -> ms watered on used_day_
};

}  // namespace irrigation
