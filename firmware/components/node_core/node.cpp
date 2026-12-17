#include "node_core.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <initializer_list>

#include "node_json.h"

namespace sfms {

namespace {

constexpr int32_t REPORT = 30 * SECOND;
constexpr int64_t DAY = 24 * 60 * MINUTE;
// New firmware must work for 20 s, and has to be accepted before the 2 minutes of FR-ADMIN-13 are over
constexpr int64_t TRIAL_MIN = 20 * SECOND, TRIAL_MAX = 100 * SECOND;
constexpr int MAX_IMAGE = 0x1d0000;  // partitions.csv

// Pins that are free, stay OFF at boot and are not used by the flash or the serial port (IF-HW-01, C-06)
constexpr uint64_t pins(std::initializer_list<int> list) {
    uint64_t mask = 0;
    for (int pin : list) mask |= 1ULL << pin;
    return mask;
}
constexpr uint64_t OUTPUT_PINS = pins({4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33});
constexpr uint64_t INPUT_PINS = OUTPUT_PINS | pins({34, 35, 36, 39});
constexpr uint64_t ADC1_PINS = pins({32, 33, 34, 35, 36, 39});

bool version_one(const cJSON* body) {
    const cJSON* v = cJSON_GetObjectItemCaseSensitive(body, "v");
    return cJSON_IsNumber(v) && v->valuedouble == 1;
}

std::string event_key(uint32_t seq) {
    char key[8];
    snprintf(key, sizeof key, "e%u", static_cast<unsigned>(seq % EVENT_SLOTS));
    return key;
}

std::string iso(int64_t epoch_ms) {
    int64_t days = epoch_ms / DAY, rest = epoch_ms % DAY;
    // Civil date from days since 1970 (Howard Hinnant's algorithm, years after 1970 only)
    days += 719468;
    const int era = static_cast<int>(days / 146097), doe = static_cast<int>(days - era * 146097LL);
    const int yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365, doy = doe - (365 * yoe + yoe / 4 - yoe / 100), mp = (5 * doy + 2) / 153;
    const int day = doy - (153 * mp + 2) / 5 + 1, month = mp < 10 ? mp + 3 : mp - 9, year = yoe + era * 400 + (month <= 2);
    char text[64];
    snprintf(text, sizeof text, "%04d-%02d-%02dT%02d:%02d:%02d.%03dZ", year, month, day, static_cast<int>(rest / 3600000),
             static_cast<int>(rest / 60000 % 60), static_cast<int>(rest / 1000 % 60), static_cast<int>(rest % 1000));
    return text;
}

}  // namespace

// ---- helpers ----
double rounded(double value, double scale) { return std::round(value * scale) / scale; }

void add_number(cJSON* object, const char* key, double value) {
    cJSON_AddItemToObject(object, key, std::isnan(value) ? cJSON_CreateNull() : cJSON_CreateNumber(value));
}

void add_text(cJSON* object, const char* key, const char* value) {
    cJSON_AddItemToObject(object, key, value ? cJSON_CreateString(value) : cJSON_CreateNull());
}

std::string take(cJSON* object) {
    char* text = cJSON_PrintUnformatted(object);
    std::string result = text ? text : "";
    cJSON_free(text);
    cJSON_Delete(object);
    return result;
}

const char* text_of(const cJSON* object, const char* key) {
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, key);
    return cJSON_IsString(item) ? item->valuestring : "";
}

int64_t days_from_civil(int y, int m, int d) {
    y -= m <= 2;
    const int era = y / 400, yoe = y - era * 400;
    const int doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    return era * 146097LL + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468;
}

std::string pin_name(int pin) {
    char name[16];
    snprintf(name, sizeof name, "gpio%d", pin);
    return name;
}

bool parse_pin(const cJSON* item, Pin kind, uint64_t& used, int8_t& pin) {
    const uint64_t allowed = kind == Pin::ANALOG ? ADC1_PINS : kind == Pin::INPUT ? INPUT_PINS : OUTPUT_PINS;
    int number = 0, end = 0;
    if (!cJSON_IsString(item) || sscanf(item->valuestring, "gpio%2d%n", &number, &end) != 1 || item->valuestring[end] || number < 0 || number > 39 ||
        !(allowed >> number & 1) || (used >> number & 1))
        return false;
    used |= 1ULL << number;
    pin = static_cast<int8_t>(number);
    return true;
}

void Reader::number(const char* key, double& value, double low, double high) {
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, key);
    if (!item) return;
    if (!cJSON_IsNumber(item) || !(item->valuedouble >= low && item->valuedouble <= high)) {
        good = false;
        return;
    }
    value = item->valuedouble;
}

void Reader::integer(const char* key, int& value, int low, int high) {
    double number_value = value;
    number(key, number_value, low, high);
    if (number_value != std::floor(number_value)) good = false;
    value = static_cast<int>(number_value);
}

void Reader::optional_integer(const char* key, int& value, int low, int high) {
    if (cJSON_IsNull(cJSON_GetObjectItemCaseSensitive(object, key))) {
        value = 0;
        return;
    }
    integer(key, value, low, high);
}

void Reader::boolean(const char* key, bool& value) {
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, key);
    if (!item) return;
    if (!cJSON_IsBool(item)) good = false;
    value = cJSON_IsTrue(item);
}

void Reader::clock(const char* key, int& minutes) {
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, key);
    if (!item) return;
    int hour = 0, minute = 0, end = 0;
    if (!cJSON_IsString(item) || sscanf(item->valuestring, "%2d:%2d%n", &hour, &minute, &end) != 2 || end != 5 || item->valuestring[5] || hour < 0 ||
        hour > 23 || minute < 0 || minute > 59) {
        good = false;
        return;
    }
    minutes = hour * 60 + minute;
}

std::string clock_text(int minutes) {
    char text[16];
    snprintf(text, sizeof text, "%02d:%02d", minutes / 60, minutes % 60);
    return text;
}

bool parse_time(const char* text, int64_t& epoch_ms) {
    int y, mo, d, h, mi, s, end = 0;
    if (sscanf(text, "%4d-%2d-%2dT%2d:%2d:%2d%n", &y, &mo, &d, &h, &mi, &s, &end) != 6) return false;
    if (y < 1970 || mo < 1 || mo > 12 || d < 1 || d > 31 || h < 0 || h > 23 || mi < 0 || mi > 59 || s < 0 || s > 60) return false;
    const char* p = text + end;
    int ms = 0;
    if (*p == '.') {
        int scale = 100;
        for (p++; *p >= '0' && *p <= '9'; p++, scale /= 10) ms += (*p - '0') * scale;
    }
    int offset = 0;
    if (strcmp(p, "Z")) {
        int oh, om;
        if ((*p != '+' && *p != '-') || sscanf(p + 1, "%2d:%2d%n", &oh, &om, &end) != 2 || p[1 + end]) return false;
        offset = (oh * 60 + om) * (*p == '-' ? -1 : 1);
    }
    epoch_ms = ((days_from_civil(y, mo, d) * 24 + h) * 60 + mi - offset) * 60000LL + s * 1000 + ms;
    return true;
}

int64_t version_number(const char* text) {
    unsigned part[3];
    int end = 0;
    if (strspn(text, "0123456789.") != strlen(text) || sscanf(text, "%3u.%3u.%3u%n", &part[0], &part[1], &part[2], &end) != 3 || text[end]) return -1;
    return (part[0] * 1000LL + part[1]) * 1000 + part[2];
}

// ---- start and records ----
BaseNode::BaseNode(const Start& start)
    : store_(start.settings), event_store_(start.events), boot_id_(start.boot_id), firmware_(start.firmware), boot_reason_(start.reason),
      utc_offset_min_(start.utc_offset_min) {
    cJSON* data = cJSON_CreateObject();
    add_text(data, "reason", boot_reason_);
    event("boot", data);
    start_trial(start.trial);
}

bool BaseNode::load_events(int slots) {
    if (events_loaded()) return true;
    for (; slots > 0 && !events_loaded(); slots--) {
        std::string text;
        if (event_store_.load(event_key(load_slot_++).c_str(), text) != Load::ok) continue;
        char boot[24], type[24];
        unsigned seq;
        long long uptime, epoch;
        int end = 0;
        if (sscanf(text.c_str(), "%23s %u %lld %lld %23s %n", boot, &seq, &uptime, &epoch, type, &end) != 5 || !end) continue;
        old_events_.push_back({boot, type, text.substr(end), seq, uptime, epoch});
    }
    if (!events_loaded()) return false;
    std::sort(old_events_.begin(), old_events_.end(), [](const Event& a, const Event& b) { return a.seq < b.seq; });
    seq_ = old_events_.empty() ? 0 : old_events_.back().seq;
    events_.swap(old_events_);
    for (Event& item : old_events_) {  // made since the start: they come after the old ones
        item.seq = ++seq_;
        if (events_.size() >= EVENT_SLOTS) events_.pop_front();
        store_event(item);
        events_.push_back(std::move(item));
    }
    old_events_.clear();
    return true;
}

void BaseNode::store_event(const Event& item) {
    char head[112];
    snprintf(head, sizeof head, "%s %u %lld %lld %s ", item.boot.c_str(), static_cast<unsigned>(item.seq), static_cast<long long>(item.uptime_ms),
             static_cast<long long>(item.epoch_ms), item.type.c_str());
    event_store_.save(event_key(item.seq).c_str(), head + item.data);  // after a failure the copy in memory is still sent
}

void BaseNode::event(const char* type, cJSON* data) {
    if (events_.size() >= EVENT_SLOTS) events_.pop_front();  // its place in flash is used again now
    Event item{boot_id_, type, take(data), ++seq_, uptime_ms_, time_valid_ ? now_ms() : 0};
    if (events_loaded()) store_event(item);
    events_.push_back(std::move(item));
}

bool BaseNode::next_event(uint32_t& seq, std::string& payload) const {
    if (events_.empty() || !time_valid_ || !events_loaded()) return false;
    const Event& item = events_.front();
    // Without a clock at that time: this boot is calculated back, an earlier boot gets the start of this one
    int64_t ts = item.epoch_ms ? item.epoch_ms : time_offset_ms_ + (item.boot == boot_id_ ? item.uptime_ms : 0);
    cJSON* body = cJSON_CreateObject();
    cJSON_AddNumberToObject(body, "v", 1);
    cJSON_AddStringToObject(body, "ts", iso(ts).c_str());
    cJSON_AddStringToObject(body, "event_id", (item.boot + "-" + std::to_string(item.seq)).c_str());
    cJSON_AddStringToObject(body, "type", item.type.c_str());
    cJSON_AddRawToObject(body, "data", item.data.c_str());
    payload = take(body);
    seq = item.seq;
    return true;
}

void BaseNode::confirm_event(uint32_t seq) {
    if (events_.empty() || events_.front().seq != seq) return;
    event_store_.erase(event_key(seq).c_str());
    events_.pop_front();
}

// ---- time and reports ----
void BaseNode::advance(uint32_t dt) {
    uptime_ms_ += dt;
    if (maintenance_ms_ == 0 || (maintenance_ms_ = sub(maintenance_ms_, dt)) > 0) return;
    cJSON* data = cJSON_CreateObject();
    add_text(data, "result", "ended");
    event("maintenance", data);
}

void BaseNode::set_time(int64_t epoch_ms) {
    time_offset_ms_ = epoch_ms - uptime_ms_;
    time_valid_ = true;
}

void BaseNode::set_connected(bool connected) {
    if (connected == connected_) return;
    connected_ = connected;
    outbox_.clear();  // values from before the interruption are old; events are stored separately
    state_in_ms_ = heartbeat_in_ms_ = 0;
}

void BaseNode::send(const char* topic, cJSON* body, int qos, bool retain) {
    if (!connected_) {
        cJSON_Delete(body);
        return;
    }
    cJSON_AddNumberToObject(body, "v", 1);
    cJSON_AddStringToObject(body, "ts", iso(now_ms()).c_str());
    outbox_.push_back({topic, take(body), qos, retain});
}

std::string BaseNode::state_json() const {
    cJSON* body = cJSON_CreateObject();
    cJSON_AddNumberToObject(body, "v", 1);
    cJSON_AddStringToObject(body, "ts", iso(now_ms()).c_str());
    cJSON_AddNumberToObject(body, "config_version", config_version());
    cJSON_AddNumberToObject(body, "maintenance_sec", seconds(maintenance_ms_));
    if (updating()) add_text(body, "update", update_state());
    add_state(body);
    return take(body);
}

void BaseNode::report(uint32_t dt) {
    if (!connected_) return;
    state_in_ms_ -= static_cast<int32_t>(dt);
    char head[40];
    snprintf(head, sizeof head, "%d %d %d %d%d ", config_version(), maintenance(), time_valid_, update_busy_, trial_);
    const std::string key = head + state_key();
    if (state_in_ms_ <= 0 || key != last_key_) {
        last_key_ = key;
        state_in_ms_ = REPORT;
        outbox_.push_back({"state", state_json(), 1, true});
    }
    heartbeat_in_ms_ -= static_cast<int32_t>(dt);
    if (heartbeat_in_ms_ > 0) return;
    heartbeat_in_ms_ = REPORT;
    cJSON* body = cJSON_CreateObject();
    cJSON_AddNumberToObject(body, "rssi", rssi_);
    cJSON_AddNumberToObject(body, "uptime_sec", static_cast<double>(uptime_ms_ / 1000));
    cJSON_AddNumberToObject(body, "free_heap", free_heap_);
    add_text(body, "firmware", firmware_);
    add_text(body, "restart_reason", boot_reason_);
    send("heartbeat", body, 0, false);
}

// ---- messages from the server ----
void BaseNode::on_config(const char* payload, size_t length) {
    cJSON* body = cJSON_ParseWithLength(payload, length);
    const bool changed = version_one(body) && configure(body);
    cJSON_Delete(body);
    if (changed) report(0);
}

// Expired, retained and repeated commands are ignored (IF-MQTT-02)
void BaseNode::on_command(const char* payload, size_t length, bool retained) {
    if (retained || !time_valid_) return;  // without a clock the node cannot know whether a command is old
    cJSON* body = cJSON_ParseWithLength(payload, length);
    const std::string id = text_of(body, "cmd_id");
    int64_t expires = 0;
    if (!version_one(body) || id.empty() || id.size() > 40 || !parse_time(text_of(body, "expires_at"), expires) || expires < now_ms() ||
        std::find(seen_.begin(), seen_.end(), id) != seen_.end()) {
        cJSON_Delete(body);
        return;
    }
    seen_.push_back(id);
    if (seen_.size() > 50) seen_.pop_front();
    const std::string channel = text_of(body, "channel"), action = text_of(body, "action");
    const cJSON* params = cJSON_GetObjectItemCaseSensitive(body, "params");
    cJSON* data = cJSON_CreateObject();
    const char* reason = channel != "node"         ? execute(channel, action, params, data)
                         : action == "maintenance" ? set_maintenance(params)
                         : action == "update"      ? ask_update(params)
                                                   : "rejected";
    cJSON_Delete(body);
    cJSON* answer = cJSON_CreateObject();
    add_text(answer, "cmd_id", id.c_str());
    add_text(answer, "result", reason ? "rejected" : "ok");
    add_text(answer, "reason", reason);
    cJSON_AddItemToObject(answer, "data", data);
    send("ack", answer, 1, false);
    after_command();
    report(0);
}

// 5 to 120 minutes, or 0 to end it (FR-ADMIN-14)
const char* BaseNode::set_maintenance(const cJSON* params) {
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(params, "duration_sec");
    const double duration = cJSON_IsNumber(item) ? item->valuedouble : -1;
    if (duration != 0 && !(duration >= 300 && duration <= 7200)) return "duration_out_of_range";
    const int32_t ms = static_cast<int32_t>(std::lround(duration * SECOND));
    if (ms || maintenance_ms_) {
        cJSON* details = cJSON_CreateObject();
        add_text(details, "result", ms ? "started" : "ended");
        add_number(details, "duration_sec", duration);
        event("maintenance", details);
    }
    maintenance_ms_ = ms;
    maintenance_changed();
    return nullptr;
}

// ---- new firmware ----
void BaseNode::update_event(const char* result, const std::string& version, const char* reason) {
    cJSON* data = cJSON_CreateObject();
    add_text(data, "result", result);
    add_text(data, "version", version.c_str());
    if (reason) add_text(data, "reason", reason);
    event("update", data);
}

const char* BaseNode::ask_update(const cJSON* params) {
    if (updating()) return "updating";
    Update next;
    next.version = text_of(params, "version");
    next.path = text_of(params, "path");
    Reader reader{params};
    reader.integer("port", next.port, 1, 65535);
    reader.integer("size", next.size, 1, MAX_IMAGE);
    if (!reader.good || !next.port || !next.size || next.path.empty() || next.path[0] != '/' || next.path.size() > 100 || version_number(next.version.c_str()) < 0)
        return "rejected";
    if (version_number(next.version.c_str()) <= version_number(firmware_)) return "older_version";
    update_ = next;
    update_busy_ = update_asked_ = true;
    update_started();
    update_event("started", next.version, nullptr);
    return nullptr;
}

bool BaseNode::next_update(Update& update) {
    if (!update_asked_) return false;
    update_asked_ = false;
    update = update_;
    return true;
}

void BaseNode::update_failed(const char* reason) {
    if (!update_busy_) return;
    update_busy_ = false;
    store_.erase("update");
    update_event("failed", update_.version, reason);
}

bool BaseNode::save_update() { return store_.save("update", update_.version + " start_failed" + broken_sensors()); }

// The stored text is "version reason sensors". The old firmware finds it when the new one has failed.
void BaseNode::start_trial(bool trial) {
    std::string text;
    const bool found = store_.load("update", text) == Load::ok;
    const size_t first = text.find(' '), second = first == std::string::npos ? first : text.find(' ', first + 1);
    update_.version = text.substr(0, first);
    trial_ = trial;
    if (trial) {
        if (second != std::string::npos) known_broken_ = text.substr(second);
        update_.version = firmware_;
        return;
    }
    if (!found) return;
    if (update_.version == firmware_) update_event("installed", update_.version, nullptr);  // the power went just after it was accepted
    else update_event("rolled_back", update_.version, first == std::string::npos ? "start_failed" : text.substr(first + 1, second - first - 1).c_str());
    store_.erase("update");
}

Trial BaseNode::trial(bool outputs_work) const {
    if (!trial_) return Trial::none;
    bool good = outputs_work && connected_ && uptime_ms_ >= TRIAL_MIN;
    const std::string broken = broken_sensors();
    for (size_t at = 0; good && at < broken.size();) {
        const size_t end = broken.find(' ', at + 1);
        good = known_broken_.find(broken.substr(at, end - at + 1)) != std::string::npos;
        at = end + 1;
    }
    return good ? Trial::passed : uptime_ms_ < TRIAL_MAX ? Trial::running : Trial::failed;
}

void BaseNode::end_trial(bool good) {
    if (!trial_) return;
    trial_ = false;
    if (good) {
        update_event("installed", update_.version, nullptr);
        store_.erase("update");
    } else {
        store_.save("update", update_.version + (connected_ ? " self_check" : " no_server"));
    }
}

}  // namespace sfms
