// Decision logic of the hydroponic node (SRS section 3.4).
//
// This component contains no hardware, network or clock code, so the same source runs on the ESP32 and in the
// tests on a PC. Call tick() with the measured inputs, then drive the outputs from outputs(). The rules are the
// same as in simulator/node.py; where the firmware is stricter, the comment says why.
#pragma once

#include <cstdint>
#include <string>

#include "node_core.h"

namespace hydro {

using namespace sfms;

// ---- channels ----
enum Part { P_PH, P_EC, P_BATTERY, P_TEMP, P_LEVEL, P_FLOAT, P_FLOW, P_MAINS, P_CIRCULATION, P_PH_UP, P_PH_DOWN, P_NUTRIENT_A, P_NUTRIENT_B, P_TOPUP, P_HIGH, PART_COUNT };
enum Dose { NO_DOSE = -1, PH_UP, PH_DOWN, NUTRIENT_A, NUTRIENT_B, DOSE_COUNT };
enum Loop { PH, EC, LOOP_COUNT };
enum Metric { M_PH, M_EC, M_TEMP, M_LEVEL, METRIC_COUNT };

struct Channels {
    int8_t pin[PART_COUNT] = {34, 35, 32, 4, 27, 33, 26, 25, 23, 16, 17, 18, 19, -1, -1};  // -1: not fitted
    bool has(Part part) const { return pin[part] >= 0; }
    bool operator==(const Channels& other) const;
};

// ---- settings sent by the server (Appendix B) ----
struct Settings {
    bool interval = false;
    int day_on_min = 15, day_off_min = 15;
    int night_on_min = 0, night_off_min = 0;       // 0: no separate night programme
    int day_start = 6 * 60, night_start = 18 * 60;  // minutes after midnight
    double ph_min = 5.5, ph_max = 6.5, ec_min = 1.2, ec_max = 1.8;
    double tank_depth_cm = 50, sensor_gap_cm = 5, battery_low_v = 12.0;
    bool automatic[LOOP_COUNT] = {false, false};
    int pulse_sec = 2, lockout_min = 10, ab_wait_sec = 5, daily_limit_sec = 60;
    int reset[LOOP_COUNT] = {0, 0};
    bool topup = false;  // FR-HYDRO-11
    int topup_start_pct = 60, topup_reset = 0;
};

struct Config {
    int version = 0;
    Settings settings;
    Channels channels;
};

// Reads `version`, `hydro` and `channels` over the values already in `config`. Returns false, with `config`
// unchanged, when any value is outside its limits (FR-HYDRO-24).
bool parse_config(const cJSON* body, Config& config);
std::string config_json(const Config& config);

// ---- inputs and outputs ----
struct Inputs {
    bool water = false;  // float contact closed; an open or cut cable reads false (FR-HYDRO-04)
    bool flow = false;
    bool mains = false;
    Sample battery_v, ph_mv, ec_mv, temp_c, distance_cm;
    bool room = false;  // high-level contact closed: water below the high level. A cut cable reads "full" (FR-HYDRO-11)
};

struct Outputs {
    bool circulation = false;
    Dose dose = NO_DOSE;  // one value, so two dosing outputs can never be ON together (FR-HYDRO-19)
    uint32_t dose_left_ms = 0;
    bool topup = false;  // normally-closed valve: no power closes it
};

// Median of the last samples, at least 5 (FR-HYDRO-12)
class Median {
public:
    void add(const Sample& sample);
    bool ready() const { return count_ >= 5; }
    double value() const;

private:
    double values_[9] = {};
    int count_ = 0, next_ = 0;
};

// Serial distance sensor (A02YYUW type): 0xFF, high byte, low byte, sum; millimetres
class DistanceReader {
public:
    bool feed(uint8_t byte);  // true when a complete, correct value has arrived
    float centimetres() const { return millimetres_ / 10.0f; }

private:
    uint8_t frame_[4] = {};
    int length_ = 0, millimetres_ = 0;
};

constexpr int MAX_PULSE_SEC = 10;  // fixed in firmware (FR-HYDRO-18)
constexpr uint32_t TOPUP_MAX_MS = 600 * 1000, TOPUP_GAP_MS = 3600 * 1000;  // fixed in firmware (FR-HYDRO-11)
constexpr double TOPUP_FULL_PCT = 98;

class HydroNode : public BaseNode {
public:
    explicit HydroNode(const Start& start);

    void tick(uint32_t dt_ms, const Inputs& in);
    Outputs outputs() const;
    const Config& config() const { return config_; }

private:
    struct Pulse {
        Dose channel = NO_DOSE;
        Dose then = NO_DOSE;
        bool manual = false;
        int32_t total_ms = 0, left_ms = 0;
        double ph = 0, ec = 0;  // readings before the dose, NAN when there are none
    };

    // storage
    void load();
    bool save_dosing(int32_t extra_ms = 0);

    // control
    void circulation(uint32_t dt, const Inputs& in);
    bool programme_on(uint32_t dt);
    void apply_circulation(bool planned);
    void flow(uint32_t dt, const Inputs& in);
    void dosing(uint32_t dt);
    void judge_effect();
    void automatic();
    bool start_pulse(Dose channel, int32_t ms, bool manual, Dose then);
    void end_pulse(bool done);
    const char* block_reason(int loop) const;
    bool over_limit(Dose channel, int32_t ms) const;
    bool limited(Dose channel) const;

    // measurement
    void sample(uint32_t dt, const Inputs& in);
    double measure(Metric metric) const;
    void publish_readings();
    void supply(const Inputs& in);
    void topup(uint32_t dt, const Inputs& in);
    void end_topup(const char* result);
    const char* topup_state() const;

    // messages
    int config_version() const override { return config_.version; }
    bool configure(const cJSON* body) override;
    const char* execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data) override;
    void maintenance_changed() override { override_ = NONE; }
    std::string broken_sensors() const override;
    void after_command() override { apply_circulation(programme_on(0)); }
    void add_state(cJSON* body) const override;
    std::string state_key() const override;
    void loop_state(Loop loop, const char*& state, const char*& reason) const;
    const char* calibrate(Loop loop, const char* point, cJSON* data);
    int32_t remaining_ms() const;

    Config config_;
    bool storage_ok_ = true;
    uint32_t storage_retry_ms_ = 0;

    // circulation. Everything is OFF at boot (NFR-REL-01).
    bool pump_ = false;
    const char* reason_ = "starting";
    bool started_ = false;
    uint32_t start_ms_ = 0, low_ms_ = 0, steady_ms_ = 0;
    bool tank_low_ = false, water_blocked_ = false;
    bool flow_ = false, flow_fault_ = false;
    uint32_t no_flow_ms_ = 0;
    enum { NONE, RUN, PAUSE } override_ = NONE;
    int32_t override_ms_ = 0;
    uint32_t phase_ms_ = 0;
    bool phase_on_ = true;

    // dosing
    int32_t lockout_ms_ = 0;
    Pulse pulse_, wait_;  // wait_: nutrient B after nutrient A
    int32_t wait_ms_ = 0;
    int32_t used_ms_[DOSE_COUNT] = {};
    uint32_t window_ms_ = 0, window_saved_ms_ = 0;  // node operating time in the current 24 h
    int no_effect_[LOOP_COUNT] = {};
    int out_count_[LOOP_COUNT] = {};
    bool watching_[LOOP_COUNT] = {};
    double before_[LOOP_COUNT] = {};
    int direction_[LOOP_COUNT] = {};
    bool refused_[DOSE_COUNT] = {};

    // measurement
    Median raw_[METRIC_COUNT], battery_;
    double reading_[METRIC_COUNT];  // NAN: fault
    int32_t sample_in_ms_ = 5000, adc_in_ms_ = 0;
    bool mains_ = true, battery_low_ = false, battery_lost_ = false;
    bool ph_calibrated_ = false, ec_calibrated_ = false;
    double ph7_mv_ = 0, ph4_mv_ = 0, dry_mv_ = 0, standard_mv_ = 0, standard_temp_ = 25;
    double pending_[LOOP_COUNT];  // first calibration point, NAN when not taken

    // top-up valve. One fill per hour, counted from boot too, so restarts cannot fill again and again.
    bool topup_on_ = false, topup_fault_ = false;
    uint32_t topup_ms_ = 0, topup_wait_ms_ = TOPUP_GAP_MS;
};

}  // namespace hydro
