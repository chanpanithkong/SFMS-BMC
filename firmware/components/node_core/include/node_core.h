// What every node does in the same way: commands, configuration, maintenance mode, records and reports.
//
// The *_core components contain no hardware, network or clock code, so the same source runs on the ESP32 and in the
// tests on a PC. Each node type adds its own rules in a class derived from BaseNode.
#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <string>

struct cJSON;

namespace sfms {

struct Sample {
    bool ok = false;  // false: the sensor does not answer
    double value = 0;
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

// Everything a node needs at its start
struct Start {
    Store& settings;
    Store& events;
    std::string boot_id;  // new at every start; it makes event IDs unique
    const char* reason;
    const char* firmware;
    int utc_offset_min = 7 * 60;
    bool trial = false;  // this firmware is new and goes away again unless it is accepted
};

// New firmware that the server offers (FR-ADMIN-13)
struct Update {
    std::string version, path;
    int port = 0, size = 0;
};

enum class Trial { none, running, passed, failed };

constexpr int EVENT_SLOTS = 200;  // IF-MQTT-03 asks for at least 100

class BaseNode {
public:
    explicit BaseNode(const Start& start);
    virtual ~BaseNode() = default;

    // Reads some of the records left from before the start and returns true after the last one. In small steps, so
    // that the control loop does not wait for the flash.
    bool load_events(int slots);

    void on_command(const char* payload, size_t length, bool retained);
    void on_config(const char* payload, size_t length);

    void set_time(int64_t epoch_ms);  // call after every time synchronisation
    bool time_valid() const { return time_valid_; }
    void set_connected(bool connected);
    void set_health(int rssi, uint32_t free_heap) { rssi_ = rssi, free_heap_ = free_heap; }

    // Messages for the broker. Only events are kept while offline.
    std::deque<Message>& outbox() { return outbox_; }
    // Oldest stored record. It stays stored until the broker has confirmed it.
    bool next_event(uint32_t& seq, std::string& payload) const;
    void confirm_event(uint32_t seq);
    size_t stored_events() const { return events_.size(); }

    std::string state_json() const;

    // ---- new firmware (FR-ADMIN-13) ----
    // The caller downloads and checks the image, then calls one of the next two.
    bool next_update(Update& update);  // true once for each accepted command
    void update_failed(const char* reason);
    bool save_update();  // before the restart: keeps which sensors work now, for the check after it
    bool updating() const { return update_busy_ || trial_; }  // dosing and strong appliances are blocked
    Trial trial(bool outputs_work = true) const;
    void end_trial(bool good);  // afterwards the caller keeps the firmware or returns to the old one

protected:
    // ---- what each node type adds ----
    virtual int config_version() const = 0;
    // Checks, saves and applies a configuration, in this order (NFR-REL-11). Returns false when nothing changed.
    virtual bool configure(const cJSON* body) = 0;
    // Returns the reason of a refusal, or null
    virtual const char* execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data) = 0;
    virtual void maintenance_changed() {}
    virtual void after_command() {}
    virtual void update_started() {}                           // switch dangerous outputs OFF
    virtual std::string broken_sensors() const { return ""; }  // names, each between spaces
    virtual void add_state(cJSON* body) const = 0;
    virtual std::string state_key() const = 0;  // a new key is reported at once

    void advance(uint32_t dt_ms);  // first in every step
    void report(uint32_t dt_ms);   // last in every step
    void event(const char* type, cJSON* data);
    void send(const char* topic, cJSON* body, int qos, bool retain);

    bool maintenance() const { return maintenance_ms_ > 0; }
    int32_t maintenance_ms() const { return maintenance_ms_; }
    int64_t now_ms() const { return time_offset_ms_ + uptime_ms_; }
    int64_t local_ms() const { return now_ms() + utc_offset_min_ * 60000LL; }

    Store& store_;

private:
    struct Event {
        std::string boot, type, data;
        uint32_t seq;
        int64_t uptime_ms, epoch_ms;  // epoch_ms 0: the clock was not set yet
    };
    void store_event(const Event& item);
    bool events_loaded() const { return load_slot_ == EVENT_SLOTS; }
    const char* set_maintenance(const cJSON* params);
    void start_trial(bool trial);
    const char* ask_update(const cJSON* params);
    void update_event(const char* result, const std::string& version, const char* reason);
    const char* update_state() const { return update_busy_ ? "downloading" : trial_ ? "checking" : nullptr; }

    Store& event_store_;
    const std::string boot_id_;
    const char* firmware_;
    const char* boot_reason_;
    const int utc_offset_min_;

    int64_t uptime_ms_ = 0, time_offset_ms_ = 0;
    int32_t maintenance_ms_ = 0;
    Update update_;
    bool update_busy_ = false, update_asked_ = false, trial_ = false;
    std::string known_broken_;  // sensors that did not work before the update either
    bool time_valid_ = false, connected_ = false;
    int rssi_ = 0;
    uint32_t free_heap_ = 0;

    std::deque<Message> outbox_;
    std::deque<Event> events_, old_events_;
    std::deque<std::string> seen_;
    uint32_t seq_ = 0;
    int load_slot_ = 0;
    std::string last_key_;
    int32_t state_in_ms_ = 0, heartbeat_in_ms_ = 0;
};

// Milliseconds since 1970 from ISO 8601 with `Z` or an offset. Returns false when the text is not a valid time.
bool parse_time(const char* text, int64_t& epoch_ms);

// 1.2.3 as one number that can be compared, or -1
int64_t version_number(const char* text);

}  // namespace sfms
