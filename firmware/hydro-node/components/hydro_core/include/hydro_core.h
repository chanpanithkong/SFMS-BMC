// Decision logic of the hydroponic node (SRS section 3.4).
//
// This component contains no hardware, network or clock code, so the same source runs on the ESP32 and in the
// tests on a PC. Call tick() with the measured inputs, then drive the outputs from outputs(). The rules are the
// same as in simulator/node.py; where the firmware is stricter, the comment says why.
#pragma once

#include <cstdint>
#include <deque>
#include <string>

struct cJSON;

namespace hydro {

// ---- channels ----
enum Part { P_PH, P_EC, P_BATTERY, P_TEMP, P_LEVEL, P_FLOAT, P_FLOW, P_MAINS, P_CIRCULATION, P_PH_UP, P_PH_DOWN, P_NUTRIENT_A, P_NUTRIENT_B, PART_COUNT };
enum Dose { NO_DOSE = -1, PH_UP, PH_DOWN, NUTRIENT_A, NUTRIENT_B, DOSE_COUNT };
enum Loop { PH, EC, LOOP_COUNT };
enum Metric { M_PH, M_EC, M_TEMP, M_LEVEL, METRIC_COUNT };

struct Channels {
    int8_t pin[PART_COUNT] = {34, 35, 32, 4, 27, 33, 26, 25, 23, 16, 17, 18, 19};  // -1: not fitted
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
struct Sample {
    bool ok = false;  // false: the sensor does not answer
    double value = 0;
};

struct Inputs {
    bool water = false;  // float contact closed; an open or cut cable reads false (FR-HYDRO-04)
    bool flow = false;
    bool mains = false;
    Sample battery_v, ph_mv, ec_mv, temp_c, distance_cm;
};

struct Outputs {
    bool circulation = false;
    Dose dose = NO_DOSE;  // one value, so two dosing outputs can never be ON together (FR-HYDRO-19)
    uint32_t dose_left_ms = 0;
};

// ---- storage ----
enum class Load { ok, missing, error };

struct Store {
    virtual ~Store() = default;
    virtual Load load(const char* key, std::string& value) = 0;
    virtual bool save(const char* key, const std::string& value) = 0;  // true only when the value is in flash
    virtual bool erase(const char* key) = 0;
};

struct Message {
    const char* topic;
    std::string payload;
    int qos;
    bool retain;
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
constexpr int EVENT_SLOTS = 200;   // FR-HYDRO-22 asks for at least 100

class HydroNode {
public:
    // `boot_id` must be new at every start; it makes event IDs unique.
    HydroNode(Store& settings, Store& events, const std::string& boot_id, const char* boot_reason, const char* firmware, int utc_offset_min = 7 * 60);

    // Reads some of the records left from before the start and returns true after the last one. In small steps, so
    // that neither circulation nor the control loop waits for the flash (FR-HYDRO-02).
    bool load_events(int slots);

    void tick(uint32_t dt_ms, const Inputs& in);
    void on_command(const char* payload, size_t length, bool retained);
    void on_config(const char* payload, size_t length);

    void set_time(int64_t epoch_ms);  // call after every time synchronisation
    void set_connected(bool connected);
    void set_health(int rssi, uint32_t free_heap) { rssi_ = rssi, free_heap_ = free_heap; }

    Outputs outputs() const;
    const Config& config() const { return config_; }

    // Messages for the broker. Only events are kept while offline.
    std::deque<Message>& outbox() { return outbox_; }
    // Oldest stored record. It stays stored until the broker has confirmed it.
    bool next_event(uint32_t& seq, std::string& payload) const;
    void confirm_event(uint32_t seq);
    size_t stored_events() const { return events_.size(); }

    std::string state_json() const;

private:
    struct Event {
        std::string boot, type, data;
        uint32_t seq;
        int64_t uptime_ms, epoch_ms;  // epoch_ms 0: the clock was not set yet
    };
    struct Pulse {
        Dose channel = NO_DOSE;
        Dose then = NO_DOSE;
        bool manual = false;
        int32_t total_ms = 0, left_ms = 0;
        double ph = 0, ec = 0;  // readings before the dose, NAN when there are none
    };

    // storage
    void load();
    void store_event(const Event& item);
    bool events_loaded() const { return load_slot_ == EVENT_SLOTS; }
    bool save_dosing(int32_t extra_ms = 0);
    void event(const char* type, cJSON* data);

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

    // messages
    void send(const char* topic, cJSON* body, int qos, bool retain);
    void report(uint32_t dt);
    std::string state_key() const;
    void loop_state(Loop loop, const char*& state, const char*& reason) const;
    const char* execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data);
    const char* calibrate(Loop loop, const char* point, cJSON* data);
    int32_t remaining_ms() const;
    int64_t now_ms() const { return time_offset_ms_ + uptime_ms_; }
    std::string iso(int64_t epoch_ms) const;

    Store& store_;
    Store& event_store_;
    const std::string boot_id_;
    const char* firmware_;
    const char* boot_reason_;
    const int utc_offset_min_;

    Config config_;
    bool storage_ok_ = true;
    uint32_t storage_retry_ms_ = 0;

    int64_t uptime_ms_ = 0, time_offset_ms_ = 0;
    bool time_valid_ = false, connected_ = false;
    int rssi_ = 0;
    uint32_t free_heap_ = 0;

    // circulation. Everything is OFF at boot (NFR-REL-01).
    bool pump_ = false;
    const char* reason_ = "starting";
    bool started_ = false;
    uint32_t start_ms_ = 0, low_ms_ = 0, steady_ms_ = 0;
    bool tank_low_ = false, water_blocked_ = false;
    bool flow_ = false, flow_fault_ = false;
    uint32_t no_flow_ms_ = 0;
    enum { NONE, RUN, PAUSE } override_ = NONE;
    int32_t override_ms_ = 0, maintenance_ms_ = 0;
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

    // messages
    std::deque<Message> outbox_;
    std::deque<Event> events_;
    std::deque<std::string> seen_;
    uint32_t seq_ = 0;
    int load_slot_ = 0;
    std::deque<Event> old_events_;
    std::string last_key_;
    int32_t state_in_ms_ = 0, heartbeat_in_ms_ = 0;
};

// Milliseconds since 1970 from ISO 8601 with `Z` or an offset. Returns false when the text is not a valid time.
bool parse_time(const char* text, int64_t& epoch_ms);

}  // namespace hydro
